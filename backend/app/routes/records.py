"""HTTP routes: payments and purchases."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException

from ..db import new_id, now_iso
from ..models import AdjustmentIn, PaymentIn, PurchaseIn
from ..services.billing import all_balances, store

router = APIRouter(prefix="/api", tags=["records"])


@router.post("/payments")
def create_payment(
    payload: PaymentIn,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=16, max_length=128)
    ] = None,
):
    current = store()
    customer = current.get_customer(payload.customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")
    if payload.amount_paise <= 0:
        raise HTTPException(status_code=422, detail="మొత్తం కావాలి")
    balance_after = all_balances().get(customer["id"], 0) - int(payload.amount_paise)
    payment = current.add_payment(
        {
            "id": new_id(),
            "customerId": customer["id"],
            "customerName": customer["name"],
            "amountPaise": int(payload.amount_paise),
            "mode": payload.mode,
            "note": payload.note,
            "balanceAfterPaise": balance_after,
            "dateISO": now_iso(),
            "createdAt": now_iso(),
        },
        idempotency_key,
    )
    return {"payment": payment, "balanceAfterPaise": payment["balanceAfterPaise"]}


@router.get("/payments")
def list_payments():
    return store().list_payments()


@router.post("/adjustments")
def create_adjustment(
    payload: AdjustmentIn,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=16, max_length=128)
    ] = None,
):
    """Record money the shop gave to a customer; it adds to what that customer owes."""
    current = store()
    customer = current.get_customer(payload.customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")
    if payload.delta_paise <= 0:
        raise HTTPException(status_code=422, detail="మొత్తం కావాలి")
    adjustment = current.add_adjustment(
        {
            "id": new_id(),
            "customerId": customer["id"],
            "refInvoiceId": None,
            "deltaPaise": int(payload.delta_paise),
            "reason": (payload.reason or "").strip() or "ఇచ్చిన అప్పు",
            "dateISO": now_iso(),
            "createdAt": now_iso(),
        },
        idempotency_key,
    )
    return {"adjustment": adjustment, "balanceAfterPaise": all_balances().get(customer["id"], 0)}


@router.post("/purchases")
def create_purchase(
    payload: PurchaseIn,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=16, max_length=128)
    ] = None,
):
    if payload.amount_paise <= 0:
        raise HTTPException(status_code=422, detail="మొత్తం కావాలి")
    purchase = store().add_purchase(
        {
            "id": new_id(),
            "amountPaise": int(payload.amount_paise),
            "note": payload.note or "సరుకు కొనుగోలు",
            "dateISO": now_iso(),
            "createdAt": now_iso(),
        },
        idempotency_key,
    )
    return purchase


@router.get("/purchases")
def list_purchases():
    return store().list_purchases()
