"""HTTP routes: stock receipts and the inventory overview."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException

from ..db import new_id, now_iso
from ..models import StockPurchaseIn
from ..money import round_quantity
from ..services.billing import inventory_rows, store

router = APIRouter(prefix="/api", tags=["inventory"])


@router.get("/inventory")
def inventory_overview():
    """What was bought in, what sold, and what is left on the shelf."""
    current = store()
    invoices = current.list_invoices()
    receipts = current.list_stock_purchases()
    bought: dict[str, dict] = {}
    for receipt in receipts:
        row = bought.setdefault(receipt["itemId"], {"qty": 0.0, "amountPaise": 0})
        row["qty"] += float(receipt.get("qty") or 0)
        row["amountPaise"] += int(receipt.get("amountPaise") or 0)

    rows = []
    for item in inventory_rows(current.list_items(), invoices):
        purchase = bought.get(item["id"], {"qty": 0.0, "amountPaise": 0})
        remaining = item.get("currentStockQty")
        rows.append(
            {
                **item,
                "purchasedQty": round_quantity(purchase["qty"]),
                "purchasedAmountPaise": purchase["amountPaise"],
                "stockValuePaise": (
                    int(round(float(remaining) * float(item["pricePaise"])))
                    if remaining is not None else 0
                ),
            }
        )

    tracked = [row for row in rows if row["stockTracked"]]
    
    # Compute void rate: percentage of invoices that are voided
    total_invoices = len(invoices)
    void_invoices = sum(1 for inv in invoices if inv.get("status") == "void")
    void_rate = (void_invoices / total_invoices * 100) if total_invoices > 0 else 0
    
    totals = {
        "itemCount": len(rows),
        "trackedItemCount": len(tracked),
        "outOfStockCount": sum(1 for row in tracked if (row["currentStockQty"] or 0) <= 0),
        "lowStockCount": sum(1 for row in tracked if row["lowStock"]),
        "stockValuePaise": sum(row["stockValuePaise"] for row in rows),
        "purchasedAmountPaise": sum(row["purchasedAmountPaise"] for row in rows),
        "receiptCount": len(receipts),
        "voidRate": round(void_rate, 1),
        "totalInvoices": total_invoices,
        "voidInvoices": void_invoices,
    }
    return {"items": rows, "receipts": receipts[:60], "totals": totals}


@router.post("/stock-purchases")
def create_stock_purchase(
    payload: StockPurchaseIn,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=16, max_length=128)
    ] = None,
):
    """Receive a delivery: the shelf count grows by the delivered quantity."""
    current = store()
    item = current.get_item(payload.item_id)
    if not item:
        raise HTTPException(status_code=404, detail="వస్తువు కనtablenames")
    qty = round_quantity(float(payload.qty))
    if qty <= 0:
        raise HTTPException(status_code=422, detail="పరిమాణం కావాలి")

    row = inventory_rows([item], current.list_invoices())[0]
    counted = round_quantity((float(row.get("currentStockQty") or 0) if row["stockTracked"] else 0.0) + qty)
    stamped = now_iso()
    updated = current.update_item(
        item["id"],
        {"stockTracked": True, "stockQty": counted, "stockCountedAt": stamped},
    )
    receipt = current.add_stock_purchase(
        {
            "id": new_id(),
            "itemId": item["id"],
            "nameTe": item["nameTe"],
            "unit": item["unit"],
            "qty": qty,
            "amountPaise": int(payload.amount_paise or 0),
            "supplier": (payload.supplier or "").strip(),
            "note": (payload.note or "").strip(),
            "dateISO": stamped,
            "createdAt": stamped,
        },
        idempotency_key,
    )
    return {
        "receipt": receipt,
        "item": updated,
        "currentStockQty": counted,
    }


@router.get("/stock-purchases")
def list_stock_purchases():
    return store().list_stock_purchases()