"""HTTP routes: catalog, customers and customer ledgers."""
from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException

from ..db import new_id, now_iso
from ..ledger import build_customer_ledger, balances_for, local_day, overdue_days
from ..models import TAX_RATES, UNITS, CustomerIn, CustomerPatch, ItemIn, ItemPatch
from ..money import round_quantity
from ..services.billing import inventory_rows, store
from ..telugu import suggest_aliases

router = APIRouter(prefix="/api", tags=["catalog"])


# --- catalog -------------------------------------------------------------

@router.post("/items")
def create_item(payload: ItemIn):
    if not payload.name_te.strip():
        raise HTTPException(status_code=422, detail="వస్తువు పేరు కావాలి")
    if payload.unit not in UNITS:
        raise HTTPException(status_code=422, detail="యూనిట్ తప్పు")
    if payload.price_paise <= 0:
        raise HTTPException(status_code=422, detail="ధర కావాలి")
    if payload.tax_rate not in TAX_RATES:
        raise HTTPException(status_code=422, detail="పన్ను రేటు తప్పు")
    doc = {"id": new_id(), **payload.model_dump(by_alias=True)}
    doc["nameTe"] = payload.name_te.strip()
    doc["aliases"] = suggest_aliases(
        doc["nameTe"], doc.get("nameEn") or "", [alias for alias in doc.get("aliases", []) if alias]
    )
    doc["stockTracked"] = payload.stock_qty is not None
    doc["stockQty"] = round_quantity(payload.stock_qty or 0)
    doc["stockCountedAt"] = now_iso() if payload.stock_qty is not None else None
    for field in ("reorderLevel", "targetStock"):
        if doc[field] is not None:
            doc[field] = round_quantity(doc[field])
    return store().add_item(doc)


@router.patch("/items/{item_id}")
def patch_item(item_id: str, payload: ItemPatch):
    patch = payload.model_dump(exclude_none=True, by_alias=True)
    if "unit" in patch and patch["unit"] not in UNITS:
        raise HTTPException(status_code=422, detail="యూనిట్ తప్పు")
    if "taxRate" in patch and patch["taxRate"] not in TAX_RATES:
        raise HTTPException(status_code=422, detail="పన్ను రేటు తప్పు")
    if "stock_qty" in payload.model_fields_set:
        patch["stockTracked"] = payload.stock_qty is not None
        patch["stockQty"] = round_quantity(payload.stock_qty or 0)
        patch["stockCountedAt"] = now_iso() if payload.stock_qty is not None else None
    for field in ("reorder_level", "target_stock"):
        if field in payload.model_fields_set:
            value = getattr(payload, field)
            key = "reorderLevel" if field == "reorder_level" else "targetStock"
            patch[key] = round_quantity(value) if value is not None else None
    updated = store().update_item(item_id, patch)
    if not updated:
        raise HTTPException(status_code=404, detail="వస్తువు కనబడలేదు")
    return updated


@router.get("/items")
def list_items():
    current = store()
    return inventory_rows(current.list_items(), current.list_invoices())


# --- customers -----------------------------------------------------------

def _classify_customer(customer_id: str, current) -> str:
    """Classify a customer as 'new' or 'returning' based on invoice history."""
    invoices = current.list_invoices()
    customer_invoices = [inv for inv in invoices if inv.get("customerId") == customer_id]
    if not customer_invoices:
        return "new"
    first_invoice_date = min(inv["dateISO"] for inv in customer_invoices)
    try:
        first_invoice = datetime.fromisoformat(first_invoice_date)
        if first_invoice.tzinfo is None:
            first_invoice = first_invoice.replace(tzinfo=current._business_tz if hasattr(current, "_business_tz") else None)
    except ValueError:
        return "returning"
    today = datetime.now(first_invoice.tzinfo) if first_invoice.tzinfo else datetime.now()
    days_since_first = (today - first_invoice).days
    return "returning" if days_since_first <= 90 else "new"


@router.get("/customers")
def list_customers():
    current = store()
    customers = current.list_customers()
    invoices = current.list_invoices()
    payments = current.list_payments()
    adjustments = current.list_adjustments()
    balances = balances_for(customers, invoices, payments, adjustments)
    today = local_day(now_iso())
    result = {
        "customers": customers,
        "balances": balances,
        "overdue": {
            customer["id"]: overdue_days(customer, invoices, payments, adjustments, today)
            for customer in customers
        },
    }
    # Add new/returning classification
    for customer in result["customers"]:
        customer["customerClass"] = _classify_customer(customer["id"], current)
    return result


@router.post("/customers")
def create_customer(payload: CustomerIn):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="పేరు కావాలి")
    phone = re.sub(r"\D", "", payload.phone)[-10:]
    doc = {
        "id": new_id(),
        "name": name,
        "phone": phone,
        "openingBalancePaise": max(0, payload.opening_balance_paise),
        "createdAt": now_iso(),
    }
    return store().add_customer(doc)


@router.patch("/customers/{customer_id}")
def patch_customer(customer_id: str, payload: CustomerPatch):
    patch = payload.model_dump(exclude_none=True, by_alias=True)
    if "phone" in patch:
        patch["phone"] = re.sub(r"\D", "", patch["phone"])[-10:]
    updated = store().update_customer(customer_id, patch)
    if not updated:
        raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")
    return updated


@router.post("/customers/{customer_id}/reminders")
def create_reminder(customer_id: str):
    """Remember that this customer was reminded today, so it is not repeated."""
    current = store()
    customer = current.get_customer(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")
    today = local_day(now_iso())
    if any(
        reminder.get("customerId") == customer_id and local_day(reminder["dateISO"]) == today
        for reminder in current.list_reminders()
    ):
        raise HTTPException(status_code=409, detail="ఈరోజే ఈ కస్టమర్‌కు గుర్తు చేశారు")
    stamp = now_iso()
    return current.add_reminder(
        {
            "id": new_id(),
            "customerId": customer_id,
            "customerName": customer["name"],
            "channel": "whatsapp",
            "dateISO": stamp,
            "createdAt": stamp,
        },
        f"{customer_id}:{today}",
    )


@router.get("/customers/{customer_id}/ledger")
def customer_ledger(customer_id: str):
    current = store()
    customer = current.get_customer(customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")
    return build_customer_ledger(
        customer,
        current.list_invoices(),
        current.list_payments(),
        current.list_adjustments(),
    )