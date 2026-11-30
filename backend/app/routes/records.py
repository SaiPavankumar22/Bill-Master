"""HTTP routes: payments and purchases."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..db import new_id, now_iso
from ..models import PaymentIn, PurchaseIn
from ..services.billing import all_balances, store

router = APIRouter(prefix="/api", tags=["records"])


@router.post("/payments")
def create_payment(payload: PaymentIn):
    current = store()
    customer = current.get_customer(payload.customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")
    if payload.amount_paise <= 0:
        raise HTTPException(status_code=422, detail="మొత్తం కావాలి")
    payment = current.add_payment(
        {
            "id": new_id(),
            "customerId": customer["id"],
            "customerName": customer["name"],
            "amountPaise": int(payload.amount_paise),
            "mode": payload.mode,
            "note": payload.note,
            "dateISO": now_iso(),
            "createdAt": now_iso(),
        }
    )
    balances = all_balances()
    return {"payment": payment, "balanceAfterPaise": balances.get(customer["id"], 0)}


@router.get("/payments")
def list_payments():
    return store().list_payments()


@router.post("/purchases")
def create_purchase(payload: PurchaseIn):
    if payload.amount_paise <= 0:
        raise HTTPException(status_code=422, detail="మొత్తం కావాలి")
    purchase = store().add_purchase(
        {
            "id": new_id(),
            "amountPaise": int(payload.amount_paise),
            "note": payload.note or "సరుకు కొనుగోలు",
            "dateISO": now_iso(),
            "createdAt": now_iso(),
        }
    )
    return purchase


@router.get("/purchases")
def list_purchases():
    return store().list_purchases()
