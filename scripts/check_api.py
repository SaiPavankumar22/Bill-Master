"""Exercise the FastAPI domain routes with an isolated temporary JSON store.

Run: python scripts/check_api.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import db  # noqa: E402
from app.ledger import local_day, local_month, overdue_days  # noqa: E402
from app.models import InvoiceIn, InvoiceLineIn, NumbersIn, PaymentIn, PurchaseIn  # noqa: E402
from app.money import included_tax, line_gross, round_quantity, to_paise  # noqa: E402
from app.routes import catalog, invoices, records, reports, speech  # noqa: E402
from app.services import billing  # noqa: E402
from app.services.nebius import _catalog_context  # noqa: E402


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print(f"ok    {message}")


with tempfile.TemporaryDirectory(prefix="bill-master-check-") as temp_dir:
    if "SEED_DEMO_HISTORY" not in os.environ:
        check(not db.config.SEED_DEMO_HISTORY, "sample financial history is opt-in by default")
    check(local_day("2026-11-28T20:00:00+00:00") == "2026-11-29",
          "UTC timestamps roll into the correct India business day")
    check(local_month("2026-03-31T20:00:00+00:00") == "2026-04",
          "UTC timestamps roll into the correct India business month")
    new_record_time = datetime.fromisoformat(db.now_iso())
    check(new_record_time.utcoffset() == timedelta(hours=5, minutes=30),
          "new records use India Standard Time")
    check(to_paise(0.005) == 1 and line_gross(3, 0.5) == 2 and included_tax(48, 28) == 11,
          "rupee, line, and included-tax rounding use half-up paise")
    check(round_quantity(1.2345) == 1.235,
          "fractional quantities use consistent half-up precision")
    check(speech.extract_numbers(NumbersIn(transcript="ఐదు వందలు"))["numbers"] == [500],
          "spoken Telugu price is extracted")
    check(speech.extract_numbers(NumbersIn(transcript="five hundred rupees"))["numbers"] == [500],
          "spoken English price is extracted")
    today_date = datetime.now(db.config.BUSINESS_TIMEZONE).date()

    def age_stamp(days_ago: int) -> str:
        return (datetime.now(db.config.BUSINESS_TIMEZONE) - timedelta(days=days_ago)).replace(
            hour=11, minute=0, second=0, microsecond=0
        ).isoformat()

    aging_customer = {"id": "aging", "name": "test", "openingBalancePaise": 0, "createdAt": age_stamp(30)}
    old_debt = {
        "id": "old", "customerId": "aging", "paymentMode": "udhar", "status": "saved",
        "totalPaise": 20000, "dateISO": age_stamp(20),
    }
    partial_payment = {"id": "partial", "customerId": "aging", "amountPaise": 5000, "dateISO": age_stamp(1)}
    check(overdue_days(aging_customer, [old_debt], [partial_payment], [], today_date.isoformat()) == 20,
          "partial payment does not hide an older outstanding balance")
    new_debt = {**old_debt, "id": "new", "totalPaise": 5000, "dateISO": age_stamp(1)}
    settled_old = {**partial_payment, "amountPaise": 20000, "dateISO": db.now_iso()}
    check(overdue_days(aging_customer, [old_debt, new_debt], [settled_old], [], today_date.isoformat()) is None,
          "FIFO payment allocation leaves only newer debt outside the overdue window")

    store = db.FileStore(Path(temp_dir) / "store.json")
    # Seed catalog and customers without sample history so every assertion is isolated.
    original_demo_flag = db.config.SEED_DEMO_HISTORY
    db.config.SEED_DEMO_HISTORY = False
    try:
        db.seed_all(store)
    finally:
        db.config.SEED_DEMO_HISTORY = original_demo_flag
    # Routes and the shared balance helper resolve the store through module globals.
    billing.store = lambda: store  # type: ignore[assignment]
    for module in (catalog, invoices, records, reports, speech):
        module.store = billing.store  # type: ignore[assignment]

    check(len(store.list_items()) == 15 and len(store.list_customers()) == 4,
          "bootstrap seed has 15 items and 4 customers")
    ai_context = _catalog_context(store.list_items(), store.list_customers())
    check("రమేష్" in ai_context and "9848012345" not in ai_context,
          "Nebius parser context includes customer names but excludes phone numbers")

    customer = store.list_customers()[0]
    sugar = next(item for item in store.list_items() if item["nameTe"] == "చక్కెర")
    opening = int(customer["openingBalancePaise"])
    created = invoices.create_invoice(InvoiceIn(
        customer_id=customer["id"], payment_mode="udhar",
        lines=[InvoiceLineIn(item_id=sugar["id"], qty=2)],
        source_transcript="రెండు కిలోల చక్కెర బాకీలో",
    ))
    invoice = created["invoice"]
    check(invoice["number"].startswith("BM/") and invoice["status"] == "saved",
          "udhar bill is stored with a sequential dated number")
    check(invoice["totalPaise"] > invoice["taxablePaise"] and invoice["taxPaise"] > 0,
          "line tax and invoice total are calculated")
    check(created["balanceAfterPaise"] == opening + invoice["totalPaise"],
          "udhar bill increases the customer balance")
    check(invoice["balanceBeforePaise"] == opening
          and invoice["balanceAfterPaise"] == created["balanceAfterPaise"],
          "stored invoice keeps its balance-before and balance-after snapshot")

    paid = records.create_payment(PaymentIn(
        customer_id=customer["id"], amount_paise=20000, mode="cash", note="smoke payment"
    ))
    check(paid["balanceAfterPaise"] == opening + invoice["totalPaise"] - 20000,
          "payment is logged and reduces the balance")
    initial_ledger = catalog.customer_ledger(customer["id"])
    opening_entry = next(entry for entry in initial_ledger["entries"] if entry["kind"] == "opening_balance")
    check(len(initial_ledger["entries"]) == 3 and opening_entry["debitPaise"] == opening
          and opening_entry["balancePaise"] == opening,
          "customer ledger shows the opening balance, bill, and payment history")

    cash_bill = invoices.create_invoice(InvoiceIn(
        customer_id=customer["id"], payment_mode="cash",
        lines=[InvoiceLineIn(item_id=sugar["id"], qty=1)],
        source_transcript="cash ledger smoke",
    ))["invoice"]
    ledger_after_cash = catalog.customer_ledger(customer["id"])
    cash_entry = next(entry for entry in ledger_after_cash["entries"] if entry["id"] == f"inv-{cash_bill['id']}")
    check(cash_bill["dateISO"] > paid["payment"]["dateISO"] and cash_entry["amountPaise"] == cash_bill["totalPaise"] and cash_entry["debitPaise"] == 0 and cash_entry["balancePaise"] == paid["balanceAfterPaise"] and ledger_after_cash["balancePaise"] == paid["balanceAfterPaise"],
          "cash bills show their sale amount without changing the udhar balance")

    purchase = records.create_purchase(PurchaseIn(amount_paise=500000, note="smoke purchase"))
    today = db.now_iso()[:10]
    daily = reports.daily_summary(date=today)
    check(purchase["amountPaise"] == 500000 and daily["purchasesPaise"] == 500000,
          "purchase appears in the daily close")
    monthly = reports.monthly_report(month=today[:7])
    check(monthly["salesPaise"] == invoice["totalPaise"] + cash_bill["totalPaise"] and monthly["taxPaise"] == invoice["taxPaise"] + cash_bill["taxPaise"],
          "monthly report includes sales and tax buckets")
    check(
        len(monthly["invoiceRecords"]) == 2
        and sum(len(record["lines"]) for record in monthly["invoiceRecords"]) == 2
        and len(monthly["paymentRecords"]) == 1
        and monthly["purchaseRecords"][0]["amountPaise"] == 500000,
        "monthly report includes invoice lines, payment records, and purchase records",
    )

    voided = invoices.void_invoice(invoice["id"])
    check(voided["invoice"]["status"] == "void" and voided["adjustment"] is not None,
          "undo keeps the invoice and creates a visible adjustment")
    check(voided["balanceAfterPaise"] == opening - 20000,
          "void reversal restores the udhar balance after the payment")
    voided_cash = invoices.void_invoice(cash_bill["id"])
    check(voided_cash["adjustment"]["deltaPaise"] == 0
          and voided_cash["balanceAfterPaise"] == opening - 20000,
          "cash invoice correction is audited without changing the udhar balance")
    corrected_month = reports.monthly_report(month=today[:7])
    check(len(corrected_month["adjustmentRecords"]) == 2
          and any(record["invoiceNumber"] == cash_bill["number"] and record["deltaPaise"] == 0
                  for record in corrected_month["adjustmentRecords"]),
          "monthly report exposes cash and udhar correction records")

print("All API flow checks passed")


