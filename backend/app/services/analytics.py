"""Read-only sales analytics shared by the JSON and MongoDB stores."""
from __future__ import annotations

from datetime import date, timedelta

from ..ledger import local_day, month_bounds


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
