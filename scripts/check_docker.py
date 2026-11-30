"""Production smoke test against an isolated Docker container.

Start the throwaway container first (no Atlas/Nebius/Sarvam credentials and no
volume, so every write lands in its own JSON store and vanishes on stop):

    docker build -t bill-master .
    docker run --rm -d --name bill-master-smoke -p 8001:8000 \
        -e MONGODB_URI= -e NEBIUS_API_KEY= -e SARVAM_API_KEY= -e SEED_DEMO_HISTORY=0 \
        -e BM_OWNER_PASSWORD=check-password bill-master
    python scripts/check_docker.py
    docker stop bill-master-smoke

If a second container wired to the real Atlas database is serving on port 8000
(`docker run --rm -d --name bill-master-check --env-file .env -p 8000:8000 bill-master`),
its daily summary is compared before and after to prove the smoke test touched
no real data. That comparison is skipped when port 8000 is not serving.
"""
from __future__ import annotations

import calendar
import json
import os
from urllib.request import Request, urlopen

SMOKE = os.environ.get("SMOKE_ORIGIN", "http://127.0.0.1:8001")
REAL = os.environ.get("REAL_ORIGIN", "http://127.0.0.1:8000")
passed = 0


OWNER_PASSWORD = os.environ.get("BM_OWNER_PASSWORD", "check-password")
COOKIE: str | None = None


def api(origin: str, path: str, payload: dict | None = None, method: str | None = None):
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
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def check(condition: bool, message: str) -> None:
    global passed
    assert condition, message
    passed += 1
    print(f"ok    {message}")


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


def daily_or_none(origin: str):
    try:
        return api(origin, "/api/summary/daily")
    except OSError:  # URLError, TimeoutError and ConnectionError are all OSErrors
        return None


real_before = daily_or_none(REAL)
health = api(SMOKE, "/api/health")
check(
    health["store"] == "file" and not health["ai"] and not health["stt"],
    "smoke container uses the isolated JSON store with AI and STT disabled",
)

html = urlopen(SMOKE + "/", timeout=20).read().decode("utf-8")
check('data-theme="dark"' in html and "/assets/" in html, "production HTML ships the dark theme")

sign_in(SMOKE)
boot = api(SMOKE, "/api/bootstrap")
check(len(boot["items"]) == 15 and len(boot["customers"]) == 4, "isolated catalog seeded")

parsed = api(SMOKE, "/api/understand", {"transcript": "రమేష్ గారికి రెండు కిలోల చక్కెర బాకీలో వేయండి"})
check(
    parsed["intent"] == "new_bill" and len(parsed["resolution"]["items"]) == 1,
    "Telugu utterance parses with the local fallback parser",
)

customer = next(c for c in boot["customers"] if "రమేష్" in c["name"])
sugar = next(i for i in boot["items"] if i["nameTe"] == "చక్కెర")
created = api(
    SMOKE,
    "/api/invoices",
    {
        "customerId": customer["id"],
        "paymentMode": "udhar",
        "sourceTranscript": "docker isolated smoke",
        "lines": [{"itemId": sugar["id"], "qty": 2}],
    },
)
invoice = created["invoice"]
check(
    created["balanceAfterPaise"] == customer["openingBalancePaise"] + invoice["totalPaise"]
    and invoice["taxPaise"] > 0,
    f"confirmed bill {invoice['number']} saved with tax and balance",
)

payment = api(SMOKE, "/api/payments", {"customerId": customer["id"], "amountPaise": 20000, "mode": "cash"})
check(payment["balanceAfterPaise"] == created["balanceAfterPaise"] - 20000, "confirmed payment reduces the balance")

ledger = api(SMOKE, f"/api/customers/{customer['id']}/ledger")
check(
    any(e["kind"] == "opening_balance" for e in ledger["entries"]) and len(ledger["entries"]) == 3,
    "ledger lists opening balance, bill and payment",
)

daily = api(SMOKE, f"/api/summary/daily?date={boot['today']}")
month = boot["today"][:7]
report = api(SMOKE, f"/api/reports/monthly?month={month}")
check(
    daily["salesPaise"] == invoice["totalPaise"] and daily["paymentsPaise"] == 20000,
    "daily close shows the sale and the collection",
)
check(
    report["taxPaise"] == invoice["taxPaise"]
    and len(report["invoiceRecords"]) == 1
    and len(report["paymentRecords"]) == 1
    and report["adjustmentRecords"] == [],
    "monthly report has the bill, payment and tax bucket",
)

latest = api(SMOKE, "/api/invoices/latest")
check(latest["id"] == invoice["id"], "latest-bill endpoint targets the new bill for undo")

void = api(SMOKE, f"/api/invoices/{invoice['id']}/void", method="POST")
check(
    void["invoice"]["status"] == "void"
    and void["adjustment"] is not None
    and void["balanceAfterPaise"] == customer["openingBalancePaise"] - 20000,
    "undo keeps the invoice, writes an adjustment and restores the balance",
)

after = api(SMOKE, f"/api/reports/monthly?month={month}")
check(
    len(after["adjustmentRecords"]) == 1 and after["adjustmentRecords"][0]["invoiceNumber"] == invoice["number"],
    "monthly report shows the dated correction after undo",
)
daily_after = api(SMOKE, f"/api/summary/daily?date={boot['today']}")
check(daily_after["salesPaise"] == 0, "daily sales drop back to zero after undo")

walk_in = api(
    SMOKE,
    "/api/invoices",
    {
        "customerId": None,
        "paymentMode": "cash",
        "sourceTranscript": "product-only walk-in smoke",
        "lines": [{"itemId": sugar["id"], "qty": 1}],
    },
)
check(
    walk_in["invoice"]["customerId"] is None and walk_in["invoice"]["paymentMode"] == "cash",
    "confirmed product-only sale saves as a cash walk-in without customer details",
)
analytics = api(SMOKE, f"/api/analytics?month={month}")
check(
    analytics["invoiceCount"] == 1
    and analytics["walkInInvoiceCount"] == 1
    and analytics["salesPaise"] == walk_in["invoice"]["totalPaise"]
    and analytics["walkInSalesPaise"] == walk_in["invoice"]["totalPaise"],
    "analytics includes walk-in sales and excludes the voided bill",
)
check(
    len(analytics["daily"]) == calendar.monthrange(int(month[:4]), int(month[5:]))[1]
    and analytics["products"][0]["quantity"] == 1
    and analytics["products"][0]["salesPaise"] == walk_in["invoice"]["totalPaise"],
    "analytics returns daily trend and product graph data",
)

real_after = daily_or_none(REAL)
if real_before is not None and real_after is not None:
    check(real_before == real_after, "real MongoDB container daily summary is unchanged by the smoke test")
else:
    print("skip  no real-data container on port 8000; isolation comparison skipped")

print(f"\nAll {passed} isolated Docker smoke checks passed")
