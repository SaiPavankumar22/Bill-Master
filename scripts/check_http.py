"""Smoke test the built frontend and FastAPI over local HTTP.

Run after ``npm run build`` with: python scripts/check_http.py
The server uses a temporary JSON store and is always stopped after the check.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "frontend" / "dist" / "index.html").exists():
    raise SystemExit("Production assets are missing. Run `npm run build` first.")


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print(f"ok    {message}")


OWNER_PASSWORD = "check-password"
COOKIE: str | None = None


def sign_in(origin: str) -> None:
    global COOKIE
    body = json.dumps({"password": OWNER_PASSWORD}).encode("utf-8")
    request = Request(
        origin + "/api/auth/login",
        data=body,
        headers={"Content-Type": "application/json", "Origin": origin},
        method="POST",
    )
    with urlopen(request, timeout=10) as response:
        COOKIE = response.headers["Set-Cookie"].split(";", 1)[0]


def api_request(
    origin: str,
    path: str,
    payload: dict | None = None,
    method: str | None = None,
    timeout: float = 5,
):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {"Origin": origin}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if COOKIE:
        headers["Cookie"] = COOKIE
    request = Request(
        origin + path,
        data=data,
        headers=headers,
        method=method or ("POST" if data is not None else "GET"),
    )
    with urlopen(request, timeout=timeout) as response:
        body = response.read()
        content_type = response.headers.get_content_type()
    return body.decode("utf-8") if content_type == "text/html" else json.loads(body)


with tempfile.TemporaryDirectory(prefix="bill-master-http-") as temp_dir:
    temp_path = Path(temp_dir)
    store_file = temp_path / "store.json"
    log_file = temp_path / "uvicorn.log"
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]

    env = os.environ.copy()
    env.update(
        {
            "BILL_MASTER_STORE_FILE": str(store_file),
            "BM_OWNER_PASSWORD": OWNER_PASSWORD,
            "MONGODB_URI": "",
            "NEBIUS_API_KEY": "",
            "SARVAM_API_KEY": "",
            "SEED_DEMO_HISTORY": "0",
        }
    )
    origin = f"http://127.0.0.1:{port}"
    process: subprocess.Popen | None = None
    try:
        with log_file.open("w", encoding="utf-8") as logs:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-u",
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--app-dir",
                    "backend",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                cwd=ROOT,
                env=env,
                stdout=logs,
                stderr=subprocess.STDOUT,
            )

            print(f"Waiting for temporary FastAPI server on {origin}…", flush=True)
            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError("FastAPI exited before becoming healthy.")
                try:
                    health = api_request(origin, "/api/health", timeout=1)
                    break
                except (URLError, TimeoutError, ConnectionError):
                    time.sleep(0.2)
            else:
                raise RuntimeError("FastAPI did not become healthy within 90 seconds.")

            html = api_request(origin, "/", timeout=20)
            check("Bill Master" in html, "FastAPI serves the production frontend")
            check(health["ok"] and health["store"] == "file" and not health["ai"],
                  "health endpoint reports isolated local fallback")

            try:
                api_request(origin, "/api/bootstrap")
                raise AssertionError("bootstrap answered without an owner session")
            except HTTPError as error:
                check(error.code == 401, "data routes reject requests without the owner session")
            sign_in(origin)
            check(api_request(origin, "/api/auth/me")["authenticated"], "owner session cookie is accepted")

            bootstrap = api_request(origin, "/api/bootstrap")
            check(len(bootstrap["items"]) == 15 and len(bootstrap["customers"]) == 4,
                  "HTTP bootstrap returns the seeded catalog and customers")

            understanding = api_request(
                origin,
                "/api/understand",
                {"transcript": "రమేష్ గారికి రెండు కిలోల చక్కెర బాకీలో వేయండి"},
            )
            check(understanding["intent"] == "new_bill" and len(understanding["resolution"]["items"]) == 1,
                  "Telugu utterance parses over HTTP")
            price_numbers = api_request(origin, "/api/numbers", {"transcript": "ఐదు వందలు"})
            check(price_numbers["numbers"] == [500], "spoken Telugu price extracts over HTTP")

            customer = next(customer for customer in bootstrap["customers"] if "రమేష్" in customer["name"])
            sugar = next(item for item in bootstrap["items"] if item["nameTe"] == "చక్కెర")
            invoice_result = api_request(
                origin,
                "/api/invoices",
                {
                    "customerId": customer["id"],
                    "paymentMode": "udhar",
                    "sourceTranscript": "HTTP integration smoke",
                    "lines": [{"itemId": sugar["id"], "qty": 2}],
                },
            )
            invoice = invoice_result["invoice"]
            check(
                invoice_result["balanceAfterPaise"] == customer["openingBalancePaise"] + invoice["totalPaise"]
                and invoice["balanceBeforePaise"] == customer["openingBalancePaise"]
                and invoice["balanceAfterPaise"] == invoice_result["balanceAfterPaise"]
                and invoice["taxPaise"] > 0,
                "udhar invoice, tax, and balance update work over HTTP",
            )
            todays_invoices = api_request(origin, f"/api/invoices?day={bootstrap['today']}")
            previous_day = (date.fromisoformat(bootstrap["today"]) - timedelta(days=1)).isoformat()
            previous_day_invoices = api_request(origin, f"/api/invoices?day={previous_day}")
            check(
                [row["id"] for row in todays_invoices] == [invoice["id"]] and not previous_day_invoices,
                "invoice archive date query uses the India business day",
            )

            payment = api_request(
                origin,
                "/api/payments",
                {"customerId": customer["id"], "amountPaise": 20000, "mode": "cash"},
            )
            ledger = api_request(origin, f"/api/customers/{customer['id']}/ledger")
            check(
                payment["balanceAfterPaise"] == invoice_result["balanceAfterPaise"] - 20000
                and len(ledger["entries"]) == 3
                and any(entry["kind"] == "opening_balance" for entry in ledger["entries"]),
                "payment and customer ledger update work over HTTP",
            )

            purchase = api_request(origin, "/api/purchases", {"amountPaise": 500000, "note": "HTTP smoke"})
            daily = api_request(origin, f"/api/summary/daily?date={bootstrap['today']}")
            month = bootstrap["today"][:7]
            report = api_request(origin, f"/api/reports/monthly?month={month}")
            check(
                daily["salesPaise"] == invoice["totalPaise"]
                and daily["purchasesPaise"] == purchase["amountPaise"]
                and report["taxPaise"] == invoice["taxPaise"]
                and len(report["invoiceRecords"]) == 1
                and report["invoiceRecords"][0]["lines"][0]["nameTe"] == "చక్కెర"
                and len(report["paymentRecords"]) == 1
                and len(report["purchaseRecords"]) == 1
                and report["adjustmentRecords"] == [],
                "purchase, daily close, and monthly tax report work over HTTP",
            )

            void = api_request(origin, f"/api/invoices/{invoice['id']}/void", method="POST")
            check(
                void["invoice"]["status"] == "void"
                and void["adjustment"] is not None
                and void["balanceAfterPaise"] == customer["openingBalancePaise"] - 20000,
                "invoice undo preserves the record and writes a balance adjustment",
            )
            report_after_void = api_request(origin, f"/api/reports/monthly?month={month}")
            check(
                len(report_after_void["adjustmentRecords"]) == 1
                and report_after_void["adjustmentRecords"][0]["invoiceNumber"] == invoice["number"],
                "monthly HTTP report includes dated invoice corrections",
            )
    except Exception:
        if log_file.exists():
            print(log_file.read_text(encoding="utf-8"), file=sys.stderr)
        raise
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

print("All HTTP integration checks passed")

