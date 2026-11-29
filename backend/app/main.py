"""FastAPI app: billing, udhar ledger, daily close, tax-ready reports."""
from __future__ import annotations

import re

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config, db
from .db import init_store, new_id, now_iso
from .ledger import (
    balances_for,
    build_customer_ledger,
    local_day,
    overdue_days,
    summarize_day,
    summarize_month,
    total_outstanding,
)
from .models import (
    CustomerIn,
    CustomerPatch,
    InvoiceIn,
    ItemIn,
    ItemPatch,
    NumbersIn,
    PaymentIn,
    PurchaseIn,
    ShopIn,
    UnderstandIn,
)
from .money import compute_totals, included_tax, line_gross, round_quantity
from .nebius import ai_understand
from .telugu import find_numbers, tokenize
from .understand import parse_local, resolve

UNITS = {"kg", "g", "litre", "ml", "pc", "packet", "dozen", "bag"}
TAX_RATES = {0, 5, 12, 18, 28}

app = FastAPI(title="బిల్ మాస్టర్ API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def store():
    return init_store()


def _all_balances():
    current = store()
    return balances_for(
        current.list_customers(),
        current.list_invoices(),
        current.list_payments(),
        current.list_adjustments(),
    )


@app.get("/api/health")
def health():
    current = store()
    return {
        "ok": True,
        "store": current.kind,
        "storeLabel": current.label,
        "ai": config.AI_ENABLED,
        "model": config.NEBIUS_MODEL if config.AI_ENABLED else None,
        "warning": db.store_warning,
        "time": now_iso(),
    }


@app.get("/api/bootstrap")
def bootstrap():
    current = store()
    customers = current.list_customers()
    invoices = current.list_invoices()
    payments = current.list_payments()
    adjustments = current.list_adjustments()
    balances = balances_for(customers, invoices, payments, adjustments)
    today = local_day(now_iso())
    overdue = {
        customer["id"]: overdue_days(customer, invoices, payments, adjustments, today) for customer in customers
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
        "serverTime": now_iso(),
    }


@app.post("/api/understand")
def understand(payload: UnderstandIn):
    transcript = payload.transcript.strip()
    if len(transcript) < 2:
        raise HTTPException(status_code=422, detail="మాట చాలా చిన్నది")
    current = store()
    items = current.list_items()
    customers = current.list_customers()

    result = ai_understand(transcript, items, customers) if config.AI_ENABLED else None
    if result is None:
        result = parse_local(transcript, items, customers)
    return resolve(result, items, customers, transcript)


@app.post("/api/numbers")
def extract_numbers(payload: NumbersIn):
    """Extract spoken Telugu/English numbers for inline price and tax entry."""
    transcript = payload.transcript.strip()
    if len(transcript) > 300:
        raise HTTPException(status_code=422, detail="వాక్యం చాలా పెద్దది")
    return {"numbers": find_numbers(tokenize(transcript))}


# --- catalog -------------------------------------------------------------


@app.post("/api/items")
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


@app.patch("/api/items/{item_id}")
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


@app.get("/api/items")
def list_items():
    return store().list_items()


# --- customers -----------------------------------------------------------


@app.get("/api/customers")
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


@app.post("/api/customers")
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


@app.patch("/api/customers/{customer_id}")
def patch_customer(customer_id: str, payload: CustomerPatch):
    patch = payload.model_dump(exclude_none=True, by_alias=True)
    if "phone" in patch:
        patch["phone"] = re.sub(r"\D", "", patch["phone"])[-10:]
    updated = store().update_customer(customer_id, patch)
    if not updated:
        raise HTTPException(status_code=404, detail="కస్టమర్ కనబడలేదు")
    return updated


@app.get("/api/customers/{customer_id}/ledger")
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


# --- invoices ------------------------------------------------------------


@app.post("/api/invoices")
def create_invoice(payload: InvoiceIn):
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
    balances_before = _all_balances()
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
            "status": "saved",
            "sourceTranscript": payload.source_transcript,
            "createdAt": date_iso,
        }
    )
    return {
        "invoice": invoice,
        "balanceAfterPaise": balance_after,
    }


@app.get("/api/invoices")
def list_invoices(day: str | None = Query(default=None)):
    invoices = store().list_invoices()
    if day:
        invoices = [invoice for invoice in invoices if local_day(invoice["dateISO"]) == day]
    return invoices


@app.post("/api/invoices/{invoice_id}/void")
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
    balances = _all_balances()
    return {
        "invoice": updated,
        "adjustment": adjustment,
        "balanceAfterPaise": balances.get(invoice["customerId"], 0) if invoice["customerId"] else 0,
    }


# --- payments / purchases ------------------------------------------------


@app.post("/api/payments")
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
    balances = _all_balances()
    return {"payment": payment, "balanceAfterPaise": balances.get(customer["id"], 0)}


@app.get("/api/payments")
def list_payments():
    return store().list_payments()


@app.post("/api/purchases")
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


@app.get("/api/purchases")
def list_purchases():
    return store().list_purchases()


# --- summaries -----------------------------------------------------------


@app.get("/api/summary/daily")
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


@app.get("/api/reports/monthly")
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


@app.post("/api/shop")
def update_shop(payload: ShopIn):
    patch = payload.model_dump(exclude_none=True)
    return store().save_shop(patch)


dist_dir = config.PROJECT_ROOT / "frontend" / "dist"
if dist_dir.exists():
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="web")
