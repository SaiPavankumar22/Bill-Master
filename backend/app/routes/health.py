"""HTTP routes: health/bootstrap."""
from __future__ import annotations

from fastapi import APIRouter

from .. import config, db
from ..db import now_iso
from ..ledger import balances_for, local_day, overdue_days
from ..services.billing import store

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health():
    current = store()
    return {
        "ok": True,
        "store": current.kind,
        "storeLabel": current.label,
        "ai": config.AI_ENABLED,
        "model": config.NEBIUS_MODEL if config.AI_ENABLED else None,
        "stt": config.STT_ENABLED,
        "sttModel": config.SARVAM_STT_MODEL if config.STT_ENABLED else None,
        "warning": db.store_warning,
        "time": now_iso(),
    }


@router.get("/bootstrap")
def bootstrap():
    current = store()
    customers = current.list_customers()
    invoices = current.list_invoices()
    payments = current.list_payments()
    adjustments = current.list_adjustments()
    balances = balances_for(customers, invoices, payments, adjustments)
    today = local_day(now_iso())
    overdue = {
        customer["id"]: overdue_days(customer, invoices, payments, adjustments, today)
        for customer in customers
    }
    return {
        "shop": current.get_shop(),
        "items": current.list_items(),
        "customers": customers,
        "balances": balances,
        "overdue": overdue,
        "today": today,
        "store": current.kind,
        "ai": config.AI_ENABLED,
        "stt": config.STT_ENABLED,
        "serverTime": now_iso(),
    }
