"""HTTP routes: daily close, monthly tax records and shop profile."""
from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException, Query

from ..db import now_iso
from ..ledger import local_day, summarize_day, summarize_month
from ..models import ShopIn
from ..money import line_gross
from ..services.analytics import build_daily_briefing, previous_month, stock_alert_details
from ..services.billing import inventory_rows, store

router = APIRouter(prefix="/api", tags=["reports"])


@router.get("/summary/daily")
def daily_summary(date: str | None = Query(default=None)):
    current = store()
    day = date or local_day(now_iso())
    return summarize_day(
        day,
        current.list_customers(),
        current.list_invoices(),
        current.list_payments(),
        current.list_purchases(),
        current.list_adjustments(),
    )


@router.get("/briefing/daily")
def daily_briefing():
    current = store()
    return build_daily_briefing(
        daily_summary(date=None),
        inventory_rows(current.list_items(), current.list_invoices()),
    )


@router.get("/reports/monthly")
def monthly_report(month: str | None = Query(default=None)):
    current = store()
    target = month or local_day(now_iso())[:7]
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", target):
        raise HTTPException(status_code=422, detail="నెల ఫార్మాట్ YYYY-MM")
    return summarize_month(
        target,
        current.get_shop(),
        current.list_customers(),
        current.list_invoices(),
        current.list_payments(),
        current.list_purchases(),
        current.list_adjustments(),
    )


@router.get("/analytics")
def sales_analytics(month: str | None = Query(default=None)):
    current = store()
    target = month or local_day(now_iso())[:7]
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", target):
        raise HTTPException(status_code=422, detail="నెల ఫార్మాట్ YYYY-MM")
    result = current.sales_analytics(target)
    previous = current.sales_analytics(previous_month(target))
    inventory = inventory_rows(current.list_items(), current.list_invoices())
    by_id = {item["id"]: item for item in inventory}
    for product in result["products"]:
        item = by_id.get(product["itemId"])
        product["stockTracked"] = bool(item and item["stockTracked"])
        product["currentStockQty"] = item["currentStockQty"] if item else None
    tracked = [item for item in inventory if item["stockTracked"]]
    low_stock = sorted(
        (item for item in tracked if item["lowStock"]),
        key=lambda item: (item["currentStockQty"], item["nameTe"]),
    )
    return {
        **result,
        "previousMonth": previous["month"],
        "previousSalesPaise": previous["salesPaise"],
        "previousInvoiceCount": previous["invoiceCount"],
        "trackedItemCount": len(tracked),
        "outOfStockCount": sum(1 for item in tracked if item["currentStockQty"] <= 0),
        "lowStockCount": len(low_stock),
        "lowStockItems": [stock_alert_details(item) for item in low_stock],
        "inventoryValuePaise": sum(
            line_gross(int(item["pricePaise"]), max(0, item["currentStockQty"])) for item in tracked
        ),
        "store": current.kind,
        "storeLabel": current.label,
    }


@router.post("/shop")
def update_shop(payload: ShopIn):
    return store().save_shop(payload.model_dump(exclude_none=True))
