"""Shared store access and balance helpers for the HTTP routes."""
from __future__ import annotations

from datetime import datetime

from ..config import BUSINESS_TIMEZONE
from ..db import init_store
from ..ledger import balances_for
from ..money import round_quantity


def store():
    """The single initialized store (MongoDB when configured, else the JSON file)."""
    return init_store()


def _business_time(value: str) -> datetime:
    """Compare aware timestamps by instant; legacy naive values are shop-local."""
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=BUSINESS_TIMEZONE)


def inventory_rows(items: list[dict], invoices: list[dict]) -> list[dict]:
    """Join catalog counts to active sales; void bills never consume stock."""
    sales: dict[str, list[tuple[datetime, float]]] = {}
    for invoice in invoices:
        if invoice.get("status", "saved") != "saved":
            continue
        sold_at = _business_time(invoice["dateISO"])
        for line in invoice.get("lines", []):
            if line.get("itemId"):
                sales.setdefault(line["itemId"], []).append((sold_at, float(line["qty"])))
    rows = []
    for item in items:
        tracked = bool(item.get("stockTracked"))
        item_sales = sales.get(item["id"], [])
        sold = round_quantity(sum(qty for _, qty in item_sales))
        current = None
        if tracked:
            counted_at = item.get("stockCountedAt")
            count_time = _business_time(counted_at) if counted_at else None
            sold_since_count = sum(
                qty for when, qty in item_sales if count_time is None or when >= count_time
            )
            current = round_quantity(float(item.get("stockQty") or 0) - sold_since_count)
        reorder_level = item.get("reorderLevel")
        target_stock = item.get("targetStock")
        low_stock = bool(
            tracked and reorder_level is not None and current <= float(reorder_level)
        )
        suggested_order = (
            round_quantity(max(0.0, float(target_stock) - current))
            if tracked and target_stock is not None else None
        )
        rows.append({
            **item,
            "stockTracked": tracked,
            "soldQty": sold,
            "currentStockQty": current,
            "lowStock": low_stock,
            "suggestedOrderQty": suggested_order,
        })
    return rows


def all_balances() -> dict[str, int]:
    """Current udhar balance per customer, derived from records on every read."""
    current = store()
    return balances_for(
        current.list_customers(),
        current.list_invoices(),
        current.list_payments(),
        current.list_adjustments(),
    )
