"""HTTP routes: catalog, customers and customer ledgers."""
from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException

from ..db import new_id, now_iso
from ..ledger import build_customer_ledger, balances_for, local_day, overdue_days
from ..models import CustomerIn, CustomerPatch, ItemIn, ItemPatch
from ..services.billing import store

router = APIRouter(prefix="/api", tags=["catalog"])

UNITS = {"kg", "g", "litre", "ml", "pc", "packet", "dozen", "bag"}
TAX_RATES = {0, 5, 12, 18, 28}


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
    doc["name_te"] = (doc.pop("nameTe") or "").strip()
    doc["aliases"] = [alias for alias in doc.get("aliases", []) if alias]
    return store().add_item(doc)


@router.patch("/items/{item_id}")
def patch_item(item_id: str, payload: ItemPatch):
    patch = payload.model_dump(exclude_none=True, by_alias=True)
    if "unit" in patch and patch["unit"] not in UNITS:
        raise HTTPException(status_code=422, detail="యూనిట్ తప్పు")
    if "taxRate" in patch and patch["taxRate"] not in TAX_RATES:
        raise HTTPException(status_code=422, detail="పన్ను రేటు తప్పు")
    updated = store().update_item(item_id, patch)
    if not updated:
        raise HTTPException(status_code=404, detail="వస్తువు కనబడలేదు")
    return updated


@router.get("/items")
def list_items():
    return store().list_items()


# --- customers -----------------------------------------------------------


@router.get("/customers")
def list_customers():
    current = store()
    customers = current.list_customers()
    invoices = current.list_invoices()
    payments = current.list_payments()
    adjustments = current.list_adjustments()
    balances = balances_for(customers, invoices, payments, adjustments)
    today = local_day(now_iso())
    return {
        "customers": customers,
        "balances": balances,
        "overdue": {
            customer["id"]: overdue_days(customer, invoices, payments, adjustments, today)
            for customer in customers
        },
    }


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
