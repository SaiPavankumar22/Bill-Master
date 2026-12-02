"""HTTP routes: the public health probe and the authenticated bootstrap."""
from __future__ import annotations

from fastapi import APIRouter

from .. import config, db
from ..db import now_iso
from ..ledger import aging_rows, balances_for, local_day, overdue_days
from ..services.billing import inventory_rows, store

router = APIRouter(prefix="/api", tags=["health"])
data_router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health():
    """Public and deliberately thin: no shop data and no storage diagnostics."""
    return {
        "ok": True,
        "store": store().kind,
        "ai": config.AI_ENABLED,
        "stt": config.STT_ENABLED,
        "tts": config.TTS_ENABLED,
        "time": now_iso(),
    }


@data_router.get("/bootstrap")
def bootstrap():
    current = store()
    customers = current.list_customers()
    invoices = current.list_invoices()
    payments = current.list_payments()
    adjustments = current.list_adjustments()
    reminders = current.list_reminders()
    balances = balances_for(customers, invoices, payments, adjustments)
    today = local_day(now_iso())
    overdue = {
        customer["id"]: overdue_days(customer, invoices, payments, adjustments, today)
        for customer in customers
    }
    return {
        "shop": current.get_shop(),
        "items": inventory_rows(current.list_items(), invoices),
        "customers": customers,
        "balances": balances,
        "overdue": overdue,
        "aging": aging_rows(customers, invoices, payments, adjustments, today, reminders),
        "today": today,
        "store": current.kind,
        "storeLabel": current.label,
        "warning": db.store_warning,
        "ai": config.AI_ENABLED,
        "stt": config.STT_ENABLED,
        "tts": config.TTS_ENABLED,
        "serverTime": now_iso(),
    }
