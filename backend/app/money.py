"""Money helpers. All amounts are integer paise; catalog prices include tax."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def round_paise(value: int | float | Decimal) -> int:
    """Round a positive monetary value to paise using the same half-up rule as the UI."""
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_quantity(qty: int | float | Decimal) -> float:
    """Keep quantities at the API's three-decimal precision with half-up rounding."""
    return float(Decimal(str(qty)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def to_paise(rupees: float) -> int:
    return round_paise(Decimal(str(rupees)) * 100)


def format_money(paise: int, symbol: bool = True) -> str:
    sign = "−" if paise < 0 else ""
    value = abs(paise) / 100
    body = f"{value:,.2f}".rstrip("0").rstrip(".")
    body = f"{value:,.2f}" if value != int(value) else f"{int(value):,}"
    return f"{sign}{'₹' if symbol else ''}{body}"


def line_gross(price_paise: int, qty: float) -> int:
    return round_paise(Decimal(price_paise) * Decimal(str(qty)))


def included_tax(gross_paise: int, rate: float) -> int:
    if not rate:
        return 0
    return round_paise(Decimal(gross_paise) * Decimal(str(rate)) / (100 + Decimal(str(rate))))


def compute_totals(lines: list[dict]) -> dict:
    buckets: dict[float, dict] = {}
    taxable = 0
    tax = 0
    total = 0
    for line in lines:
        gross = line_gross(int(line["pricePaise"]), float(line["qty"]))
        line_tax = included_tax(gross, float(line.get("taxRate") or 0))
        line_taxable = gross - line_tax
        total += gross
        tax += line_tax
        taxable += line_taxable
        rate = float(line.get("taxRate") or 0)
        bucket = buckets.setdefault(rate, {"rate": rate, "taxablePaise": 0, "taxPaise": 0})
        bucket["taxablePaise"] += line_taxable
        bucket["taxPaise"] += line_tax
    return {
        "taxablePaise": taxable,
        "taxPaise": tax,
        "totalPaise": total,
        "taxByRate": [buckets[key] for key in sorted(buckets)],
    }


def financial_year_label(date_iso: str) -> str:
    from datetime import datetime

    parsed = datetime.fromisoformat(date_iso)
    year, month = parsed.year, parsed.month
    start = year if month >= 4 else year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"
