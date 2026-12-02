"""Derived balances and summaries. Balances are never stored, always recomputed."""
from __future__ import annotations

from datetime import date, datetime

from .config import BUSINESS_TIMEZONE


def local_day(iso: str) -> str:
    try:
        parsed = datetime.fromisoformat(iso)
        if parsed.tzinfo is None:
            return parsed.date().isoformat()
        return parsed.astimezone(BUSINESS_TIMEZONE).date().isoformat()
    except ValueError:
        return iso[:10]


def local_month(iso: str) -> str:
    return local_day(iso)[:7]


def udhar_delta(invoice: dict) -> int:
    """A voided udhar bill keeps its debit; a reversal adjustment cancels it."""
    return int(invoice["totalPaise"]) if invoice.get("paymentMode") == "udhar" else 0


def balances_for(customers: list[dict], invoices: list[dict], payments: list[dict], adjustments: list[dict]) -> dict[str, int]:
    balances = {customer["id"]: int(customer.get("openingBalancePaise") or 0) for customer in customers}
    for invoice in invoices:
        customer_id = invoice.get("customerId")
        if customer_id:
            balances[customer_id] = balances.get(customer_id, 0) + udhar_delta(invoice)
    for payment in payments:
        balances[payment["customerId"]] = balances.get(payment["customerId"], 0) - int(payment["amountPaise"])
    for adjustment in adjustments:
        customer_id = adjustment.get("customerId")
        if customer_id:
            balances[customer_id] = balances.get(customer_id, 0) + int(adjustment["deltaPaise"])
    return balances


def total_outstanding(customers: list[dict], invoices: list[dict], payments: list[dict], adjustments: list[dict]) -> int:
    return sum(max(0, value) for value in balances_for(customers, invoices, payments, adjustments).values())


def build_customer_ledger(customer: dict, invoices: list[dict], payments: list[dict], adjustments: list[dict]) -> dict:
    rows: list[dict] = []
    opening_balance = int(customer.get("openingBalancePaise") or 0)
    if opening_balance and customer.get("createdAt"):
        rows.append(
            {
                "id": f"opening-{customer['id']}",
                "kind": "opening_balance",
                "dateISO": customer["createdAt"],
                "label": "ప్రారంభ నిల్వ",
                "debitPaise": max(0, opening_balance),
                "creditPaise": max(0, -opening_balance),
            }
        )
    for invoice in invoices:
        if invoice.get("customerId") != customer["id"]:
            continue
        mode_label = "బాకీ" if invoice.get("paymentMode") == "udhar" else "నగDVD"
        if invoice.get("status") == "void":
            mode_label += " · రద్దు"
        rows.append(
            {
                "id": f"inv-{invoice['id']}",
                "kind": "invoice",
                "dateISO": invoice["dateISO"],
                "label": f"{invoice['number']} · {mode_label}",
                "ref": invoice["number"],
                "amountPaise": int(invoice["totalPaise"]),
                "debitPaise": udhar_delta(invoice),
                "creditPaise": 0,
                "transcript": invoice.get("sourceTranscript"),
            }
        )
    for payment in payments:
        if payment["customerId"] != customer["id"]:
            continue
        mode = {"upi": "UPI", "cash": "నగDVD", "other": "ఇతర"}.get(payment.get("mode", "cash"), "నగDVD")
        rows.append(
            {
                "id": f"pay-{payment['id']}",
                "kind": "payment",
                "dateISO": payment["dateISO"],
                "label": f"చెల్లింపు · {mode}",
                "debitPaise": 0,
                "creditPaise": int(payment["amountPaise"]),
                "transcript": payment.get("note"),
            }
        )
    for adjustment in adjustments:
        if adjustment["customerId"] != customer["id"]:
            continue
        delta = int(adjustment["deltaPaise"])
        rows.append(
            {
                "id": f"adj-{adjustment['id']}",
                "kind": "adjustment",
                "dateISO": adjustment["dateISO"],
                "label": adjustment["reason"],
                "ref": adjustment.get("refInvoiceId"),
                "debitPaise": delta if delta > 0 else 0,
                "creditPaise": -delta if delta < 0 else 0,
            }
        )

    rows.sort(key=lambda row: row["dateISO"])

    running = 0 if customer.get("createdAt") else opening_balance
    entries = []
    for row in rows:
        running += row["debitPaise"] - row["creditPaise"]
        entries.append({**row, "balancePaise": running})
    entries.reverse()

    return {
        "customer": customer,
        "balancePaise": running,
        "entries": entries,
        "lastActivityISO": rows[-1]["dateISO"] if rows else None,
    }


def summarize_day(
    day: str,
    customers: list[dict],
    invoices: list[dict],
    payments: list[dict],
    purchases: list[dict],
    adjustments: list[dict],
) -> dict:
    day_invoices = [
        invoice for invoice in invoices
        if local_day(invoice["dateISO"]) == day and invoice.get("status", "saved") == "saved"
    ]
    day_payments = [payment for payment in payments if local_day(payment["dateISO"]) == day]
    day_purchases = [purchase for purchase in purchases if local_day(purchase["dateISO"]) == day]

    sales = sum(int(invoice["totalPaise"]) for invoice in day_invoices)
    cash = sum(int(invoice["totalPaise"]) for invoice in day_invoices if invoice.get("paymentMode") == "cash")

    return {
        "dateISO": day,
        "salesPaise": sales,
        "cashPaise": cash,
        "udharPaise": sales - cash,
        "paymentsPaise": sum(int(payment["amountPaise"]) for payment in day_payments),
        "outstandingPaise": total_outstanding(customers, invoices, payments, adjustments),
        "invoiceCount": len(day_invoices),
        "purchasesPaise": sum(int(purchase["amountPaise"]) for purchase in day_purchases),
        "taxPaise": sum(int(invoice["taxPaise"]) for invoice in day_invoices),
        "bills": sorted(day_invoices, key=lambda invoice: invoice["dateISO"], reverse=True),
    }


def month_bounds(month: str) -> tuple[str, str]:
    year, month_number = (int(part) for part in month.split("-"))
    start = date(year, month_number, 1)
    end = date(year + (1 if month_number == 12 else 0), 1 if month_number == 12 else month_number + 1, 1)
    end = date.fromordinal(end.toordinal() - 1)
    return start.isoformat(), end.isoformat()


def summarize_month(
    month: str,
    shop: dict,
    customers: list[dict],
    invoices: list[dict],
    payments: list[dict],
    purchases: list[dict],
    adjustments: list[dict],
) -> dict:
    month_invoices = [
        invoice for invoice in invoices
        if local_month(invoice["dateISO"]) == month and invoice.get("status", "saved") == "saved"
    ]
    month_payments = [payment for payment in payments if local_month(payment["dateISO"]) == month]
    month_purchases = [purchase for purchase in purchases if local_month(purchase["dateISO"]) == month]

    buckets: dict[float, dict] = {}
    sales = 0
    cash = 0
    for invoice in month_invoices:
        total = int(invoice["totalPaise"])
        sales += total
        if invoice.get("paymentMode") == "cash":
            cash += total
        for line in invoice["lines"]:
            rate = float(line.get("taxRate") or 0)
            bucket = buckets.setdefault(rate, {"rate": rate, "taxablePaise": 0, "taxPaise": 0})
            bucket["taxablePaise"] += int(line["taxablePaise"])
            bucket["taxPaise"] += int(line["taxPaise"])

    tax_rows = [buckets[key] for key in sorted(buckets)]
    purchases_total = sum(int(purchase["amountPaise"]) for purchase in month_purchases)
    customers_by_id = {customer["id"]: customer for customer in customers}
    invoices_by_id = {invoice["id"]: invoice for invoice in invoices}
    from_iso, to_iso = month_bounds(month)

    return {
        "month": month,
        "salesPaise": sales,
        "cashPaise": cash,
        "udharPaise": sales - cash,
        "taxPaise": sum(row["taxPaise"] for row in tax_rows),
        "taxablePaise": sum(row["taxablePaise"] for row in tax_rows),
        "paymentsPaise": sum(int(payment["amountPaise"]) for payment in month_payments),
        "purchasesPaise": purchases_total,
        "netPaise": sales - purchases_total,
        "outstandingPaise": total_outstanding(customers, invoices, payments, adjustments),
        "invoiceCount": len(month_invoices),
        "taxByRate": tax_rows,
        "invoiceRecords": [
            {
                "number": invoice["number"],
                "dateISO": invoice["dateISO"],
                "customerName": invoice["customerName"],
                "paymentMode": invoice["paymentMode"],
                "totalPaise": int(invoice["totalPaise"]),
                "taxablePaise": int(invoice["taxablePaise"]),
                "taxPaise": int(invoice["taxPaise"]),
                "lines": [
                    {
                        "nameTe": line["nameTe"],
                        "qty": line["qty"],
                        "unit": line["unit"],
                        "unitPricePaise": int(line["unitPricePaise"]),
                        "taxRate": float(line["taxRate"]),
                        "grossPaise": int(line["grossPaise"]),
                        "taxablePaise": int(line["taxablePaise"]),
                        "taxPaise": int(line["taxPaise"]),
                    }
                    for line in invoice["lines"]
                ],
            }
            for invoice in sorted(month_invoices, key=lambda value: value["dateISO"])
        ],
        "paymentRecords": [
            {
                "dateISO": payment["dateISO"],
                "customerName": payment["customerName"],
                "amountPaise": int(payment["amountPaise"]),
                "mode": payment.get("mode", "cash"),
                "note": payment.get("note") or "",
            }
            for payment in sorted(month_payments, key=lambda value: value["dateISO"])
        ],
        "purchaseRecords": [
            {
                "dateISO": purchase["dateISO"],
                "amountPaise": int(purchase["amountPaise"]),
                "note": purchase.get("note") or "",
            }
            for purchase in sorted(month_purchases, key=lambda value: value["dateISO"])
        ],
        "adjustmentRecords": [
            {
                "dateISO": adjustment["dateISO"],
                "customerName": customers_by_id.get(adjustment.get("customerId"), {}).get("name", ""),
                "invoiceNumber": invoices_by_id.get(adjustment.get("refInvoiceId"), {}).get("number", ""),
                "deltaPaise": int(adjustment.get("deltaPaise") or 0),
                "reason": adjustment.get("reason") or "",
            }
            for adjustment in sorted(adjustments, key=lambda value: value["dateISO"])
            if local_month(adjustment["dateISO"]) == month
        ],
        "fromISO": from_iso,
        "toISO": to_iso,
        "shop": shop,
    }


AGING_BUCKETS = (
    ("d0to15", 0, 15),
    ("d16to30", 16, 30),
    ("d31to60", 31, 60),
    ("d60plus", 61, None),
)


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=BUSINESS_TIMEZONE)
    return parsed.astimezone(BUSINESS_TIMEZONE)


def unpaid_charges(customer: dict, invoices: list[dict], payments: list[dict], adjustments: list[dict], today: str) -> list[tuple[date, int]] | None:
    """Charges with money still owed, oldest first; credits pay the oldest debt first."""
    transactions: list[tuple[datetime, int]] = []
    try:
        if int(customer.get("openingBalancePaise") or 0) > 0:
            opening_date = customer.get("createdAt") or f"{today}T12:00:00+05:30"
            transactions.append((_parse_time(opening_date), int(customer["openingBalancePaise"])))

        voided_udhar = {
            invoice["id"] for invoice in invoices
            if invoice.get("customerId") == customer["id"]
            and invoice.get("paymentMode") == "udhar"
            and invoice.get("status") == "void"
        }
        for invoice in invoices:
            if (
                invoice.get("customerId") == customer["id"]
                and invoice.get("paymentMode") == "udhar"
                and invoice.get("status", "saved") != "void"
            ):
                transactions.append((_parse_time(invoice["dateISO"]), int(invoice["totalPaise"])))
        for payment in payments:
            if payment.get("customerId") == customer["id"]:
                transactions.append((_parse_time(payment["dateISO"]), -int(payment["amountPaise"])))
        for adjustment in adjustments:
            if adjustment.get("customerId") != customer["id"]:
                continue
            if adjustment.get("refInvoiceId") in voided_udhar:
                continue
            transactions.append((_parse_time(adjustment["dateISO"]), int(adjustment["deltaPaise"])))
    except (KeyError, TypeError, ValueError):
        return None

    transactions.sort(key=lambda transaction: transaction[0])
    charges: list[list[int | date]] = []
    unapplied_credit = 0
    for occurred_at, delta in transactions:
        if delta > 0:
            covered = min(delta, unapplied_credit)
            unapplied_credit -= covered
            remaining = delta - covered
            if remaining:
                charges.append([occurred_at.date(), remaining])
        elif delta < 0:
            credit = -delta
            for charge in charges:
                remaining = int(charge[1])
                covered = min(remaining, credit)
                charge[1] = remaining - covered
                credit -= covered
                if not credit:
                    break
            unapplied_credit += credit

    return [
        (charge[0], int(charge[1]))
        for charge in charges
        if int(charge[1]) > 0
    ]


def overdue_days(customer: dict, invoices: list[dict], payments: list[dict], adjustments: list[dict], today: str) -> int | None:
    """Age the oldest unpaid charge, applying credits to the oldest debt first."""
    charges = unpaid_charges(customer, invoices, payments, adjustments, today)
    if not charges:
        return None
    try:
        today_date = date.fromisoformat(today)
    except ValueError:
        return None
    age = (today_date - min(charged_on for charged_on, _ in charges)).days
    return age if age >= 15 else None


def _bucket_key(age: int) -> str:
    for key, low, high in AGING_BUCKETS:
        if age >= low and (high is None or age <= high):
            return key
    return "d0to15"


def aging_rows(
    customers: list[dict],
    invoices: list[dict],
    payments: list[dict],
    adjustments: list[dict],
    today: str,
    reminders: list[dict] | None = None,
) -> dict:
    """Pending udhar per customer, bucketed by how long its oldest unpaid charge has waited."""
    empty_buckets = {key: 0 for key, *_ in AGING_BUCKETS}
    try:
        today_date = date.fromisoformat(today)
    except ValueError:
        return {"customers": [], "totals": {"balancePaise": 0, "buckets": empty_buckets}}

    balances = balances_for(customers, invoices, payments, adjustments)
    last_reminders: dict[str, str] = {}
    for reminder in reminders or []:
        customer_id = reminder.get("customerId")
        date_iso = reminder.get("dateISO")
        if not customer_id or not date_iso:
            continue
        if customer_id not in last_reminders or date_iso > last_reminders[customer_id]:
            last_reminders[customer_id] = date_iso

    grouped: dict[str, dict[str, list[dict]]] = {}
    for kind, records in (("invoices", invoices), ("payments", payments), ("adjustments", adjustments)):
        for record in records:
            customer_id = record.get("customerId")
            if customer_id:
                grouped.setdefault(customer_id, {"invoices": [], "payments": [], "adjustments": []})[kind].append(record)

    rows: list[dict] = []
    for customer in customers:
        records = grouped.get(customer["id"], {})
        charges = unpaid_charges(
            customer,
            records.get("invoices", []),
            records.get("payments", []),
            records.get("adjustments", []),
            today,
        )
        if not charges:
            continue

        buckets = dict(empty_buckets)
        oldest_days = 0
        for charged_on, amount in charges:
            age = max(0, (today_date - charged_on).days)
            buckets[_bucket_key(age)] += amount
            oldest_days = max(oldest_days, age)

        last_payment: date | None = None
        for payment in records.get("payments", []):
            try:
                paid_on = _parse_time(payment["dateISO"]).date()
            except (KeyError, TypeError, ValueError):
                continue
            if last_payment is None or paid_on > last_payment:
                last_payment = paid_on

        last_reminder = last_reminders.get(customer["id"])
        rows.append(
            {
                "customerId": customer["id"],
                "customerName": customer["name"],
                "balancePaise": max(0, balances.get(customer["id"], 0)),
                "oldestDays": oldest_days,
                "daysSinceLastPayment": max(0, (today_date - last_payment).days) if last_payment else None,
                "bucketKey": _bucket_key(oldest_days),
                "buckets": buckets,
                "lastReminderISO": last_reminder,
                "remindedToday": bool(last_reminder) and local_day(last_reminder) == today,
            }
        )

    rows.sort(key=lambda row: (-row["oldestDays"], -row["balancePaise"], row["customerName"]))
    return {
        "customers": rows,
        "totals": {
            "balancePaise": sum(row["balancePaise"] for row in rows),
            "buckets": {key: sum(row["buckets"][key] for row in rows) for key, *_ in AGING_BUCKETS},
        },
    }