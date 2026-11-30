"""Read-only sales analytics shared by the JSON and MongoDB stores."""
from __future__ import annotations

from datetime import date, timedelta

from ..ledger import local_day, month_bounds


def _speech_rupees(paise: int) -> str:
    rupees, remainder = divmod(abs(paise), 100)
    amount = f"{rupees}.{remainder:02d}".rstrip("0").rstrip(".")
    return f"{'-' if paise < 0 else ''}{amount}"


def build_daily_briefing(summary: dict, inventory: list[dict]) -> dict:
    """One Telugu DTO for visible and spoken daily briefing responses."""
    out = sorted(
        (item for item in inventory if item["stockTracked"] and item["currentStockQty"] <= 0),
        key=lambda item: (item["currentStockQty"], item["nameTe"]),
    )
    shown = out[:3]
    invoice_count = int(summary["invoiceCount"])
    text = (
        f"ఈ రోజు అమ్మకం {_speech_rupees(summary['salesPaise'])} రూపాయలు, "
        f"{invoice_count} {'బిల్లు' if invoice_count == 1 else 'బిల్లులు'}. "
        f"నగదు {_speech_rupees(summary['cashPaise'])} రూపాయలు, "
        f"బాకీ {_speech_rupees(summary['udharPaise'])} రూపాయలు. "
        f"వసూలు {_speech_rupees(summary['paymentsPaise'])} రూపాయలు. "
        f"మొత్తం బాకీ {_speech_rupees(summary['outstandingPaise'])} రూపాయలు. "
    )
    if shown:
        text += "స్టాక్ అయిపోయినవి: " + ", ".join(item["nameTe"] for item in shown) + "."
        if len(out) > len(shown):
            text += f" ఇంకా {len(out) - len(shown)} వస్తువుల స్టాక్ అయిపోయింది."
    else:
        text += "స్టాక్ అయిపోయిన వస్తువులు లేవు."
    return {
        "dateISO": summary["dateISO"],
        "text": text,
        "salesPaise": summary["salesPaise"],
        "cashPaise": summary["cashPaise"],
        "udharPaise": summary["udharPaise"],
        "paymentsPaise": summary["paymentsPaise"],
        "outstandingPaise": summary["outstandingPaise"],
        "invoiceCount": invoice_count,
        "outOfStockCount": len(out),
        "outOfStockItems": [
            {
                "itemId": item["id"],
                "nameTe": item["nameTe"],
                "unit": item["unit"],
                "currentStockQty": item["currentStockQty"],
            }
            for item in shown
        ],
    }


def previous_month(month: str) -> str:
    year, month_number = (int(part) for part in month.split("-"))
    return f"{year - (1 if month_number == 1 else 0):04d}-{12 if month_number == 1 else month_number - 1:02d}"


def analytics_frame(month: str) -> dict:
    start, end = month_bounds(month)
    first = date.fromisoformat(start)
    last = date.fromisoformat(end)
    days = []
    current = first
    while current <= last:
        days.append({"date": current.isoformat(), "salesPaise": 0, "invoiceCount": 0})
        current += timedelta(days=1)
    return {
        "month": month,
        "fromISO": start,
        "toISO": end,
        "salesPaise": 0,
        "cashPaise": 0,
        "udharPaise": 0,
        "walkInSalesPaise": 0,
        "invoiceCount": 0,
        "walkInInvoiceCount": 0,
        "daily": days,
        "products": [],
    }


def summarize_analytics(month: str, invoices: list[dict]) -> dict:
    result = analytics_frame(month)
    daily = {row["date"]: row for row in result["daily"]}
    products: dict[str, dict] = {}
    for invoice in invoices:
        invoice_day = local_day(invoice["dateISO"])
        if invoice.get("status", "saved") != "saved" or invoice_day[:7] != month:
            continue
        total = int(invoice["totalPaise"])
        result["salesPaise"] += total
        result["invoiceCount"] += 1
        if invoice.get("paymentMode") == "cash":
            result["cashPaise"] += total
        else:
            result["udharPaise"] += total
        if not invoice.get("customerId"):
            result["walkInSalesPaise"] += total
            result["walkInInvoiceCount"] += 1
        day = daily[invoice_day]
        day["salesPaise"] += total
        day["invoiceCount"] += 1
        for line in invoice["lines"]:
            key = line.get("itemId") or line["nameTe"]
            product = products.setdefault(key, {
                "itemId": key,
                "nameTe": line["nameTe"],
                "unit": line["unit"],
                "quantity": 0,
                "salesPaise": 0,
            })
            product["quantity"] += float(line["qty"])
            product["salesPaise"] += int(line["grossPaise"])
    result["products"] = sorted(products.values(), key=lambda row: (-row["salesPaise"], row["nameTe"]))
    return result
