"""HTTP routes: catalog, customers and customer ledgers."""
from __future__ import annotations

import re
from datetime import date

from fastapi import APIRouter, HTTPException

from ..db import new_id, now_iso
from ..ledger import build_customer_ledger, balances_for, local_day, overdue_days
from ..models import TAX_RATES, UNITS, CustomerIn, CustomerPatch, ItemIn, ItemPatch
from ..money import round_quantity
from ..services.billing import inventory_rows, store
from ..telugu import suggest_aliases

router = APIRouter(prefix="/api", tags=["catalog"])


# --- catalog -------------------------------------------------------------

def _normalized_name(item: dict) -> str:
    return " ".join((item.get("nameTe") or item.get("nameEn") or "").split()).casefold()


def _duplicate_item(
    items: list[dict],
    name_te: str,
    name_en: str,
    unit: str,
    exclude_id: str | None = None,
) -> dict | None:
    """The same name in the same unit is a duplicate; another unit is a different item."""
    target_te = " ".join((name_te or "").split()).casefold()
    target_en = " ".join((name_en or "").split()).casefold()
    for item in items:
        if exclude_id and item.get("id") == exclude_id:
            continue
        if item.get("unit") != unit:
            continue
        if _normalized_name(item) == target_te:
            return item
        if target_en and " ".join((item.get("nameEn") or "").split()).casefold() == target_en:
            return item
    return None


def _duplicate_error(duplicate: dict) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail=(
            f"{duplicate.get('nameTe') or duplicate.get('nameEn')} · {duplicate.get('unit')} "
            "ఇప్పటికే ఉంది. అదే పేరుతో వేరే యూనిట్ ఉంటే మాత్రమే కొత్త వస్తువు చేర్చండి."
        ),
    )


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
    duplicate = _duplicate_item(store().list_items(), doc["nameTe"], doc.get("nameEn") or "", doc["unit"])
    if duplicate:
        raise _duplicate_error(duplicate)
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
    current = store()
    existing_items = current.list_items()
    target = next((item for item in existing_items if item["id"] == item_id), None)
    if target:
        next_te = patch.get("nameTe", target["nameTe"])
        next_en = patch.get("nameEn", target.get("nameEn") or "")
        next_unit = patch.get("unit", target["unit"])
        identity_changed = (
            next_te != target["nameTe"]
            or next_en != (target.get("nameEn") or "")
            or next_unit != target["unit"]
        )
        if identity_changed:
            duplicate = _duplicate_item(
                existing_items, next_te, next_en, next_unit, exclude_id=item_id
            )
            if duplicate:
                raise _duplicate_error(duplicate)
    updated = current.update_item(item_id, patch)
    if not updated:
        raise HTTPException(status_code=404, detail="వస్తువు కనబడలేదు")
    return updated


@router.get("/items")
def list_items():
    current = store()
    return inventory_rows(current.list_items(), current.list_invoices())


@router.delete("/items/{item_id}")
def delete_item(item_id: str):
    current = store()
    if not current.get_item(item_id):
        raise HTTPException(status_code=404, detail="వస్తువు కనబడలేదు")
    on_bills = any(
        any(line.get("itemId") == item_id for line in invoice.get("lines", []))
        for invoice in current.list_invoices()
    )
    received = any(
        receipt.get("itemId") == item_id for receipt in current.list_stock_purchases()
    )
    if on_bills or received:
        raise HTTPException(
            status_code=409,
            detail=(
                "ఈ వస్తువు బిల్లులు లేదా సరుకు రసీదుల్లో ఉంది, "
                "అందుకే తొలగించలేము. పాత బిల్లులు, స్టాక్ చరిత్ర భద్రంగా ఉండాలి."
            ),
        )
    current.delete_item(item_id)
    return {"deleted": True}


# --- customers -----------------------------------------------------------

def _classify_customer(customer_id: str, invoices: list[dict]) -> str:
    """'new' until the customer's first bill is more than 90 days old, else 'returning'."""
    bill_days = sorted(
        local_day(invoice["dateISO"])
        for invoice in invoices
        if invoice.get("customerId") == customer_id
    )
    if not bill_days:
        return "new"
    try:
        first = date.fromisoformat(bill_days[0])
        today = date.fromisoformat(local_day(now_iso()))
    except ValueError:
        return "returning"
    return "new" if (today - first).days <= 90 else "returning"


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
        customer["customerClass"] = _classify_customer(customer["id"], invoices)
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


@router.delete("/customers/{customer_id}")
def delete_customer(customer_id: str):
    current = store()
    if not current.get_customer(customer_id):
        raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")
    in_use = (
        any(invoice.get("customerId") == customer_id for invoice in current.list_invoices())
        or any(payment.get("customerId") == customer_id for payment in current.list_payments())
        or any(
            adjustment.get("customerId") == customer_id
            for adjustment in current.list_adjustments()
        )
        or any(reminder.get("customerId") == customer_id for reminder in current.list_reminders())
    )
    if in_use:
        raise HTTPException(
            status_code=409,
            detail=(
                "ఈ కస్టమర్‌కు బిల్లులు, చెల్లింపులు లేదా బాకీ ఉన్నాయి, "
                "అందుకే తొలగించలేము. లెక్కలు తప్పక ఉండాలి."
            ),
        )
    current.delete_customer(customer_id)
    return {"deleted": True}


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