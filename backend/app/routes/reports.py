"""HTTP routes: daily close, monthly tax records and shop profile."""
from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException, Query

from ..db import now_iso
from ..ledger import local_day, summarize_day, summarize_month
from ..models import ShopIn
from ..services.billing import store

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
    return {
        **current.sales_analytics(target),
        "store": current.kind,
        "storeLabel": current.label,
    }


@router.post("/shop")
def update_shop(payload: ShopIn):
    return store().save_shop(payload.model_dump(exclude_none=True))
