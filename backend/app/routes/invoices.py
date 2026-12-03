"""HTTP routes: bills, the latest bill and audit-preserving void."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query

from ..db import new_id, now_iso
from ..ledger import local_day
from ..models import InvoiceIn
from ..money import compute_totals, included_tax, line_gross, round_quantity
from ..services.billing import all_balances, store

router = APIRouter(prefix="/api", tags=["invoices"])


@router.post("/invoices")
def create_invoice(
    payload: InvoiceIn,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", min_length=16, max_length=128)
    ] = None,
):
    current = store()
    if not payload.lines:
        raise HTTPException(status_code=422, detail="బిల్లులో వస్తువులు లేవు")
    if payload.payment_mode == "udhar" and not payload.customer_id:
        raise HTTPException(status_code=422, detail="బాకీ బిల్లుకు కస్టమర్ కావాలి")

    items = {item["id"]: item for item in current.list_items()}
    customer = None
    if payload.customer_id:
        customer = current.get_customer(payload.customer_id)
        if not customer:
            raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")

    lines = []
    totals_input = []
    for line in payload.lines:
        item = items.get(line.item_id)
        if not item:
            raise HTTPException(status_code=404, detail="వస్తువు కనబడలేదు")
        qty = round_quantity(float(line.qty))
        if not 0 < qty <= 1000:
            raise HTTPException(status_code=422, detail="పరిమాణం తప్పు")
        gross = line_gross(int(item["pricePaise"]), qty)
        tax = included_tax(gross, float(item["taxRate"]))
        lines.append(
            {
                "itemId": item["id"],
                "nameTe": item["nameTe"],
                "nameEn": item.get("nameEn") or item["nameTe"],
                "qty": qty,
                "unit": item["unit"],
                "unitPricePaise": item["pricePaise"],
                "taxRate": item["taxRate"],
                "grossPaise": gross,
                "taxablePaise": gross - tax,
                "taxPaise": tax,
            }
        )
        totals_input.append({"pricePaise": item["pricePaise"], "qty": qty, "taxRate": item["taxRate"]})

    totals = compute_totals(totals_input)
    date_iso = now_iso()
    show_gst = payload.show_gst
    if show_gst is None:
        show_gst = current.get_shop().get("showGst", True)
    balances_before = all_balances()
    balance_before = balances_before.get(customer["id"], 0) if customer else 0
    balance_after = (
        balance_before + totals["totalPaise"]
        if customer and payload.payment_mode == "udhar"
        else balance_before
    )
    invoice = current.add_invoice(
        {
            "id": new_id(),
            "number": current.next_invoice_number(date_iso),
            "dateISO": date_iso,
            "customerId": customer["id"] if customer else None,
            "customerName": customer["name"] if customer else "వాక్-ఇన్ కస్టమర్",
            "lines": lines,
            "taxablePaise": totals["taxablePaise"],
            "taxPaise": totals["taxPaise"],
            "totalPaise": totals["totalPaise"],
            "balanceBeforePaise": balance_before,
            "balanceAfterPaise": balance_after,
            "paymentMode": payload.payment_mode,
            "showGst": show_gst,
            "status": "saved",
            "sourceTranscript": payload.source_transcript,
            "createdAt": date_iso,
        },
        idempotency_key,
    )
    return {
        "invoice": invoice,
        "balanceAfterPaise": invoice["balanceAfterPaise"],
    }


@router.get("/invoices")
def list_invoices(day: str | None = Query(default=None)):
    invoices = store().list_invoices()
    if day:
        invoices = [invoice for invoice in invoices if local_day(invoice["dateISO"]) == day]
    return invoices


@router.get("/invoices/latest")
def latest_invoice():
    """The newest bill still standing, so undo never has to download the archive."""
    for invoice in store().list_invoices():
        if invoice["status"] == "saved":
            return invoice
    raise HTTPException(status_code=404, detail="రద్దు చేయడానికి బిల్లు లేదు")


@router.post("/invoices/{invoice_id}/void")
def void_invoice(invoice_id: str):
    """Never delete an invoice: mark it void and write a visible reversal entry."""
    current = store()
    invoice = current.get_invoice(invoice_id)
    if not invoice:
        raise HTTPException(status_code=404, detail="బిల్లు కనబడలేదు")
    if invoice["status"] == "void":
        raise HTTPException(status_code=409, detail="ఈ బిల్లు ఇప్పటికే రద్దు చేయబడింది")

    updated = current.set_invoice_status(invoice_id, "void")
    delta = -int(invoice["totalPaise"]) if invoice["paymentMode"] == "udhar" and invoice["customerId"] else 0
    adjustment = current.add_adjustment(
        {
            "id": new_id(),
            "customerId": invoice.get("customerId"),
            "refInvoiceId": invoice_id,
            "deltaPaise": delta,
            "reason": f"రద్దు సర్దుబాటు · {invoice['number']}",
            "dateISO": now_iso(),
            "createdAt": now_iso(),
        }
    )
    balances = all_balances()
    return {
        "invoice": updated,
        "adjustment": adjustment,
        "balanceAfterPaise": balances.get(invoice["customerId"], 0) if invoice["customerId"] else 0,
    }
