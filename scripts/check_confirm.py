"""Regression check: no record is written before explicit confirmation.

Run after `npm run build` with: python scripts/check_confirm.py

The app's confirmation gate lives in the UI, so this check proves the API-side
invariant the gate relies on: parsing (including repeated parsing that a review
would do) writes nothing, and every record appears only after its explicit POST.
It also proves the archive endpoint the undo button now uses returns the latest
bill regardless of the business day.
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


def api_request(origin: str, path: str, payload: dict | None = None, method: str | None = None, timeout: float = 8):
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
        return json.loads(response.read())


def api_call(origin: str, path: str, *, data: bytes | None = None, content_type: str | None = None, timeout: float = 8):
    """Request that keeps the HTTP status, for endpoints that refuse by design."""
    headers = {"Origin": origin}
    if content_type or data is not None:
        headers["Content-Type"] = content_type or "application/json"
    if COOKIE:
        headers["Cookie"] = COOKIE
    request = Request(origin + path, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read() or b"null")
    except HTTPError as error:
        return error.code, json.loads(error.read() or b"null")


def snapshot(origin: str) -> dict:
    bootstrap = api_request(origin, "/api/bootstrap")
    return {
        "invoices": len(api_request(origin, "/api/invoices")),
        "payments": len(api_request(origin, "/api/payments")),
        "purchases": len(api_request(origin, "/api/purchases")),
        "balances": bootstrap["balances"],
        "stock": {
            item["id"]: {
                key: item.get(key)
                for key in ("stockQty", "stockCountedAt", "currentStockQty", "soldQty",
                            "reorderLevel", "targetStock", "lowStock", "suggestedOrderQty")
            }
            for item in bootstrap["items"]
        },
    }


with tempfile.TemporaryDirectory(prefix="bill-master-confirm-") as temp_dir:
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
                [sys.executable, "-u", "-m", "uvicorn", "app.main:app", "--app-dir", "backend",
                 "--host", "127.0.0.1", "--port", str(port)],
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
                    api_request(origin, "/api/health", timeout=1)
                    break
                except (URLError, TimeoutError, ConnectionError):
                    time.sleep(0.2)
            else:
                raise RuntimeError("FastAPI did not become healthy within 90 seconds.")

            sign_in(origin)
            baseline = snapshot(origin)
            check(
                baseline["invoices"] == 0 and baseline["payments"] == 0 and baseline["purchases"] == 0,
                "isolated store starts with no bills, payments, or purchases",
            )

            status, _ = api_call(origin, "/api/invoices/latest")
            check(status == 404, "latest-bill endpoint says there is nothing to undo on an empty store")
            status, _ = api_call(
                origin, "/api/transcribe", data=b"not-real-webm" * 128, content_type="audio/webm"
            )
            check(status == 503 and snapshot(origin) == baseline,
                  "unconfigured speech-to-text refuses without writing anything")
            status, _ = api_call(
                origin, "/api/speak",
                data=json.dumps({"text": "బిల్లు సేవ్ అయింది"}, ensure_ascii=False).encode("utf-8"),
            )
            check(status == 503 and snapshot(origin) == baseline,
                  "unconfigured Sarvam speech output refuses without writing anything")

            bootstrap = api_request(origin, "/api/bootstrap")
            customer = next(row for row in bootstrap["customers"] if row["name"] == "సూరజ్")
            sugar = next(item for item in bootstrap["items"] if item["nameTe"] == "చక్కెర")
            rice = next(item for item in bootstrap["items"] if item["nameTe"] == "సోనా మసూరి బియ్యం")
            api_request(origin, f"/api/items/{sugar['id']}", {
                "stockQty": 10, "reorderLevel": 12, "targetStock": 20,
            }, method="PATCH")
            baseline = snapshot(origin)

            # --- parsing must never write -------------------------------------
            for utterance, intent in [
                ("రమేష్ గారికి రెండు కిలోల చక్కెర, ఒక ఆయిల్ ప్యాకెట్ బాకీలో వేయండి", "new_bill"),
                ("రమేష్ గారు 200 ఇచ్చారు", "payment"),
                ("ఈ రోజు 5000 సరుకు కొన్నాను", "purchase"),
                ("చక్కెర స్టాక్ ఎంత ఉంది?", "stock_query"),
                ("స్టాక్ అయిపోయినవి ఏవి?", "stock_query"),
                ("చక్కెర స్టాక్ సున్నా", "stock_recount"),
            ]:
                parsed = api_request(origin, "/api/understand", {"transcript": utterance})
                check(parsed["intent"] == intent, f"{intent} parses without writing")

            check(snapshot(origin) == baseline,
                  "parsing bills, records, stock queries and recount reviews writes nothing")

            # A review the shopkeeper abandons: repeated parsing, no confirm.
            api_request(origin, "/api/understand", {"transcript": "సూరజ్‌కి 500 గ్రాముల పప్పు నగదు"})
            api_request(origin, "/api/understand", {"transcript": "సూరజ్‌కి 500 గ్రాముల పప్పు నగదు"})
            api_request(origin, "/api/understand", {"transcript": "చక్కెర స్టాక్ 25 ఉంచు"})
            check(snapshot(origin) == baseline,
                  "abandoned bill and physical-stock reviews leave records and stock baselines untouched")

            # --- explicit confirm writes exactly one record -------------------
            first = api_request(
                origin,
                "/api/invoices",
                {
                    "customerId": customer["id"],
                    "paymentMode": "udhar",
                    "sourceTranscript": "confirm-gate check",
                    "lines": [{"itemId": sugar["id"], "qty": 2}],
                },
            )
            after_first = snapshot(origin)
            check(
                after_first["invoices"] == 1 and after_first["purchases"] == 0
                and after_first["stock"][sugar["id"]]["suggestedOrderQty"] == 12
                and after_first["balances"][customer["id"]] == customer["openingBalancePaise"] + first["invoice"]["totalPaise"],
                "a confirmed bill updates reorder guidance without creating a purchase",
            )

            api_request(
                origin,
                "/api/payments",
                {"customerId": customer["id"], "amountPaise": 20000, "mode": "cash"},
            )
            after_payment = snapshot(origin)
            check(
                after_payment["payments"] == 1
                and after_payment["balances"][customer["id"]] == after_first["balances"][customer["id"]] - 20000,
                "payment is written only by its own confirmed POST",
            )

            api_request(origin, "/api/purchases", {"amountPaise": 500000, "note": "confirm-gate check"})
            after_purchase = snapshot(origin)
            check(after_purchase["purchases"] == 1, "purchase is written only by its own confirmed POST")

            # Parsing again after real records must still be side-effect free.
            api_request(origin, "/api/understand", {"transcript": "రమేష్ గారికి ఒక కిలో చక్కెర బాకీలో"})
            sold_query = api_request(origin, "/api/understand", {"transcript": "చక్కెర ఎన్ని అమ్మాయి?"})
            check(sold_query["resolution"]["items"][0]["soldQty"] == 2,
                  "read-only sold query derives the active-invoice quantity")
            briefing = api_request(origin, "/api/briefing/daily")
            daily_close = api_request(origin, "/api/summary/daily")
            check(all(briefing[key] == daily_close[key]
                      for key in ("salesPaise", "cashPaise", "udharPaise", "paymentsPaise", "outstandingPaise", "invoiceCount"))
                  and briefing["stockAlertCount"] == 1
                  and briefing["stockAlertItems"][0]["suggestedOrderQty"] == 12,
                  "daily briefing uses the same daily-close metrics and current reorder guidance")
            check(snapshot(origin) == after_purchase,
                  "parsing and daily briefing generation after saved records still write nothing")

            # --- undo uses the archive, so yesterday's bill is reachable ------
            second = api_request(
                origin,
                "/api/invoices",
                {
                    "customerId": customer["id"],
                    "paymentMode": "udhar",
                    "sourceTranscript": "confirm-gate check 2",
                    "lines": [{"itemId": rice["id"], "qty": 1}],
                },
            )
            status, latest = api_call(origin, "/api/invoices/latest")
            check(status == 200 and latest["id"] == second["invoice"]["id"],
                  "latest-bill endpoint returns the newest saved bill in one request")
            archive = api_request(origin, "/api/invoices")
            today = bootstrap["today"]
            yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
            check(
                archive[0]["id"] == second["invoice"]["id"] and len(archive) == 2,
                "archive returns the latest bill first, independent of the business day",
            )
            check(
                api_request(origin, f"/api/invoices?day={yesterday}") == [],
                "day-filtered list omits older bills, so undo must not use it",
            )

            balance_before_void = snapshot(origin)["balances"][customer["id"]]
            void = api_request(origin, f"/api/invoices/{second['invoice']['id']}/void", method="POST")
            check(
                void["invoice"]["status"] == "void"
                and void["adjustment"] is not None
                and void["balanceAfterPaise"] == balance_before_void - second["invoice"]["totalPaise"],
                "voiding the latest bill keeps the invoice and reverses the balance",
            )
            status, latest_after_void = api_call(origin, "/api/invoices/latest")
            check(status == 200 and latest_after_void["id"] == first["invoice"]["id"],
                  "latest-bill endpoint skips voided bills so undo targets the last standing one")
            final = snapshot(origin)
            check(
                final["invoices"] == 2
                and all(row["status"] in {"saved", "void"} for row in api_request(origin, "/api/invoices")),
                "corrections never delete saved invoices",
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

print("\nAll confirmation-gate checks passed")
