"""Shared store access and balance helpers for the HTTP routes."""
from __future__ import annotations

from ..db import init_store
from ..ledger import balances_for


def store():
    """The single initialized store (MongoDB when configured, else the JSON file)."""
    return init_store()


def all_balances() -> dict[str, int]:
    """Current udhar balance per customer, derived from records on every read."""
    current = store()
    return balances_for(
        current.list_customers(),
        current.list_invoices(),
        current.list_payments(),
        current.list_adjustments(),
    )
