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
from app.models import InvoiceIn, InvoiceLineIn, ItemIn, ItemPatch, NumbersIn, PaymentIn, PurchaseIn  # noqa: E402
from app.money import included_tax, line_gross, round_quantity, to_paise  # noqa: E402
from app.routes import catalog, invoices, records, reports, speech  # noqa: E402
from app.services import billing  # noqa: E402
from app.services.analytics import build_daily_briefing  # noqa: E402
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
    offset_item = {
        "id": "offset-stock", "stockTracked": True, "stockQty": 20,
        "stockCountedAt": "2026-06-01T12:00:00+05:30",
    }
    offset_invoices = [
        {"dateISO": "2026-06-01T01:29:00-05:00", "status": "saved",
         "lines": [{"itemId": "offset-stock", "qty": 2}]},
        {"dateISO": "2026-06-01T06:30:00Z", "status": "saved",
         "lines": [{"itemId": "offset-stock", "qty": 3}]},
        {"dateISO": "2026-06-01T01:31:00-05:00", "status": "saved",
         "lines": [{"itemId": "offset-stock", "qty": 4}]},
    ]
    offset_row = billing.inventory_rows([offset_item], offset_invoices)[0]
    check(offset_row["soldQty"] == 9 and offset_row["currentStockQty"] == 13,
          "stock counts compare equivalent and later instants across timestamp offsets")
    earlier_item = {
        "id": "earlier-stock", "stockTracked": True, "stockQty": 20,
        "stockCountedAt": "2026-06-01T01:00:00-05:00",
    }
    earlier_sale = [{"dateISO": "2026-06-01T10:59:00+05:30", "status": "saved",
                     "lines": [{"itemId": "earlier-stock", "qty": 2}]}]
    earlier_row = billing.inventory_rows([earlier_item], earlier_sale)[0]
    check(earlier_row["soldQty"] == 2 and earlier_row["currentStockQty"] == 20,
          "sales before a stock count stay excluded across timestamp offsets")
    naive_item = {**offset_item, "id": "naive-stock", "stockCountedAt": "2026-06-01T12:00:00"}
    naive_sale = [{"dateISO": "2026-06-01T06:31:00Z", "status": "saved",
                   "lines": [{"itemId": "naive-stock", "qty": 1}]}]
    check(billing.inventory_rows([naive_item], naive_sale)[0]["currentStockQty"] == 19,
          "naive stock counts use shop-local time against offset-aware sales")
    reorder_rows = billing.inventory_rows([
        {"id": "at-level", "stockTracked": True, "stockQty": 5,
         "reorderLevel": 5, "targetStock": 9},
        {"id": "above-level", "stockTracked": True, "stockQty": 6,
         "reorderLevel": 5, "targetStock": 4},
        {"id": "untracked-reorder", "stockTracked": False,
         "reorderLevel": 5, "targetStock": 9},
        {"id": "negative", "stockTracked": True, "stockQty": 1,
         "reorderLevel": 2, "targetStock": 5},
    ], [{"status": "saved", "dateISO": "2026-06-01T12:00:00+05:30",
         "lines": [{"itemId": "negative", "qty": 3}]}])
    reorder_by_id = {item["id"]: item for item in reorder_rows}
    check(reorder_by_id["at-level"]["lowStock"]
          and reorder_by_id["at-level"]["suggestedOrderQty"] == 4
          and not reorder_by_id["above-level"]["lowStock"]
          and reorder_by_id["above-level"]["suggestedOrderQty"] == 0
          and not reorder_by_id["untracked-reorder"]["lowStock"]
          and reorder_by_id["untracked-reorder"]["suggestedOrderQty"] is None
          and reorder_by_id["negative"]["currentStockQty"] == -2
          and reorder_by_id["negative"]["lowStock"]
          and reorder_by_id["negative"]["suggestedOrderQty"] == 7,
          "reorder guidance handles threshold equality, zero suggestions, untracked and negative stock")
    briefing_summary = {
        "dateISO": "2026-11-30", "salesPaise": 12345, "cashPaise": 10000,
        "udharPaise": 2345, "paymentsPaise": 500, "outstandingPaise": 9000, "invoiceCount": 1,
    }
    daily_metric_keys = (
        "salesPaise", "cashPaise", "udharPaise", "paymentsPaise", "outstandingPaise", "invoiceCount",
    )
    briefing_fixture = build_daily_briefing(briefing_summary, [
        {"id": f"out-{index}", "nameTe": f"వస్తువు {index}", "unit": "packet",
         "stockTracked": True, "currentStockQty": 0}
        for index in range(4)
    ] + [
        {"id": "available", "nameTe": "అందుబాటులో", "unit": "packet",
         "stockTracked": True, "currentStockQty": 2},
        {"id": "untracked", "nameTe": "ట్రాకింగ్ లేదు", "unit": "packet",
         "stockTracked": False, "currentStockQty": None},
    ])
    check(all(briefing_fixture[key] == briefing_summary[key] for key in daily_metric_keys)
          and briefing_fixture["outOfStockCount"] == 4
          and [item["itemId"] for item in briefing_fixture["outOfStockItems"]]
          == ["out-0", "out-1", "out-2"]
          and briefing_fixture["stockAlertCount"] == 4
          and [item["itemId"] for item in briefing_fixture["stockAlertItems"]]
          == ["out-0", "out-1", "out-2"]
          and all(name not in briefing_fixture["text"]
                  for name in ("వస్తువు 3", "అందుబాటులో", "ట్రాకింగ్ లేదు"))
          and "12,345" not in briefing_fixture["text"]
          and "123.45 రూపాయలు" in briefing_fixture["text"]
          and "ఇంకా 1 వస్తువుల స్టాక్ తగ్గింది" in briefing_fixture["text"],
          "daily briefing keeps every exact metric and speaks only three urgent-stock items")
    reorder_briefing = build_daily_briefing(briefing_summary, [
        {"id": "low", "nameTe": "తక్కువ చక్కెర", "unit": "packet", "stockTracked": True,
         "currentStockQty": 2, "lowStock": True, "reorderLevel": 5,
         "targetStock": 10, "suggestedOrderQty": 8},
        {"id": "available", "nameTe": "అందుబాటులో", "unit": "packet", "stockTracked": True,
         "currentStockQty": 20, "lowStock": False, "suggestedOrderQty": 0},
    ])
    check(reorder_briefing["outOfStockCount"] == 0
          and reorder_briefing["stockAlertCount"] == 1
          and reorder_briefing["stockAlertItems"][0]["suggestedOrderQty"] == 8
          and "తక్కువ చక్కెర 8 ప్యాకెట్లు కొనండి" in reorder_briefing["text"]
          and "అందుబాటులో" not in reorder_briefing["text"],
          "spoken reorder guidance includes only urgent items and their suggested quantity")
    exact_total = 8_000_000_000_000_001
    exact_briefing = build_daily_briefing({**briefing_summary, "salesPaise": exact_total}, [])
    check(exact_briefing["salesPaise"] == exact_total
          and "80000000000000.01 రూపాయలు" in exact_briefing["text"],
          "large paise totals are spoken exactly without float rounding")
    empty_briefing = build_daily_briefing({
        "dateISO": "2026-11-30", "salesPaise": 0, "cashPaise": 0, "udharPaise": 0,
        "paymentsPaise": 0, "outstandingPaise": 0, "invoiceCount": 0,
    }, [])
    check("0 రూపాయలు" in empty_briefing["text"]
          and "స్టాక్ అయిపోయిన వస్తువులు లేవు" in empty_briefing["text"],
          "zero-sale and zero-stock briefing states use natural Telugu")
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
    created_item = catalog.create_item(ItemIn.model_validate({
        "nameTe": "  పరీక్ష వస్తువు  ", "unit": "packet", "pricePaise": 1250, "taxRate": 5,
    }))
    stored_item = store.get_item(created_item["id"])
    visible_items = store.list_items()
    check(created_item["nameTe"] == "పరీక్ష వస్తువు" and "name_te" not in created_item
          and stored_item == created_item and created_item in visible_items
          and created_item["reorderLevel"] is None and created_item["targetStock"] is None,
          "POST /api/items persists a trimmed nameTe with blank reorder fields by default")
    configured_item = catalog.patch_item(created_item["id"], ItemPatch.model_validate({
        "reorderLevel": 4.1234, "targetStock": 10,
    }))
    check(configured_item["reorderLevel"] == 4.123 and configured_item["targetStock"] == 10,
          "item patches persist reorder fields at the shared quantity precision")
    cleared_item = catalog.patch_item(created_item["id"], ItemPatch.model_validate({
        "reorderLevel": None, "targetStock": None,
    }))
    check(cleared_item["reorderLevel"] is None and cleared_item["targetStock"] is None,
          "explicitly cleared reorder fields stay blank")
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

    tracked = catalog.create_item(ItemIn.model_validate({
        "nameTe": "స్టాక్ పరీక్ష", "unit": "packet", "pricePaise": 1000,
        "taxRate": 0, "stockQty": 10, "reorderLevel": 8, "targetStock": 20,
    }))
    tracked_sale = invoices.create_invoice(InvoiceIn(
        payment_mode="cash", lines=[InvoiceLineIn(item_id=tracked["id"], qty=2.5)],
    ))["invoice"]
    tracked_row = next(item for item in catalog.list_items() if item["id"] == tracked["id"])
    check(tracked_row["stockTracked"] and tracked_row["currentStockQty"] == 7.5
          and tracked_row["soldQty"] == 2.5 and tracked_row["lowStock"]
          and tracked_row["suggestedOrderQty"] == 12.5,
          "active sales reduce current stock and immediately update reorder guidance")
    trends = reports.sales_analytics(month=today[:7])
    product = next(row for row in trends["products"] if row["itemId"] == tracked["id"])
    check(product["currentStockQty"] == 7.5 and trends["trackedItemCount"] == 1
          and trends["outOfStockCount"] == 0 and trends["lowStockCount"] == 1
          and trends["lowStockItems"][0]["itemId"] == tracked["id"]
          and trends["lowStockItems"][0]["suggestedOrderQty"] == 12.5
          and trends["inventoryValuePaise"] == 7500
          and trends["previousMonth"] < today[:7],
          "advanced analytics joins stock value, availability and previous-month data")
    daily_briefing = reports.daily_briefing()
    daily_close = reports.daily_summary(date=today)
    check(all(daily_briefing[key] == daily_close[key] for key in daily_metric_keys)
          and daily_briefing["outOfStockCount"] == 0
          and daily_briefing["stockAlertCount"] == 1
          and "12.5 ప్యాకెట్లు కొనండి" in daily_briefing["text"],
          "daily briefing route reuses exact daily-close values and current reorder guidance")
    invoices.void_invoice(tracked_sale["id"])
    restored = next(item for item in catalog.list_items() if item["id"] == tracked["id"])
    check(restored["currentStockQty"] == 10 and restored["soldQty"] == 0,
          "voiding a bill restores stock and removes its sold quantity")
    check(not restored["lowStock"] and restored["suggestedOrderQty"] == 10,
          "voiding a bill also recalculates the suggested order quantity")
    catalog.patch_item(tracked["id"], ItemPatch.model_validate({"stockQty": 20}))
    recounted = next(item for item in catalog.list_items() if item["id"] == tracked["id"])
    check(recounted["currentStockQty"] == 20 and recounted["stockQty"] == 20,
          "a manual stock recount becomes the new inventory baseline")
    check(not recounted["lowStock"] and recounted["suggestedOrderQty"] == 0,
          "a manual stock recount updates the suggested order quantity")
    catalog.patch_item(tracked["id"], ItemPatch.model_validate({"stockQty": None}))
    untracked = next(item for item in catalog.list_items() if item["id"] == tracked["id"])
    check(not untracked["stockTracked"] and untracked["currentStockQty"] is None,
          "stock tracking can be switched off without deleting sales history")
    check(not untracked["lowStock"] and untracked["suggestedOrderQty"] is None
          and untracked["stockCountedAt"] is None,
          "untracked items never produce low-stock guidance")

print("All API flow checks passed")


