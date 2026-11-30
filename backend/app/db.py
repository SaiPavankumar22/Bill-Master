"""Storage layer: MongoDB Atlas via pymongo, with a JSON-file fallback."""
from __future__ import annotations

import copy
import json
import logging
import os
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from . import config
from .money import compute_totals, financial_year_label, included_tax, line_gross
from .seed import (
    SEED_CUSTOMERS,
    SEED_HISTORY,
    SEED_ITEMS,
    SEED_PAYMENTS,
    SEED_PURCHASES,
    SEED_SHOP,
)

log = logging.getLogger("billmaster.db")


def now_iso() -> str:
    # Preserve subsecond order so a payment and bill created within one second
    # still produce a truthful running balance in the customer ledger.
    return datetime.now(config.BUSINESS_TIMEZONE).isoformat(timespec="microseconds")


def new_id() -> str:
    return uuid.uuid4().hex


class Store:
    """Domain repository; backends only implement the small primitives below."""

    kind = "file"
    label = "local JSON store"

    # --- primitives -----------------------------------------------------
    def _all(self, collection: str) -> list[dict]:
        raise NotImplementedError

    def _insert(self, collection: str, doc: dict) -> dict:
        raise NotImplementedError

    def _get(self, collection: str, doc_id: str) -> dict | None:
        raise NotImplementedError

    def _patch(self, collection: str, doc_id: str, patch: dict) -> dict | None:
        raise NotImplementedError

    def _next_seq(self, key: str) -> int:
        raise NotImplementedError

    # --- shop -----------------------------------------------------------
    def get_shop(self) -> dict:
        return self._get("shop", "shop") or dict(SEED_SHOP)

    def save_shop(self, patch: dict) -> dict:
        if not self._get("shop", "shop"):
            self._insert("shop", {"id": "shop", **SEED_SHOP})
        return self._patch("shop", "shop", patch) or self.get_shop()

    # --- items ----------------------------------------------------------
    def list_items(self) -> list[dict]:
        return sorted(self._all("items"), key=lambda item: item["nameTe"])

    def get_item(self, item_id: str) -> dict | None:
        return self._get("items", item_id)

    def add_item(self, doc: dict) -> dict:
        return self._insert("items", doc)

    def update_item(self, item_id: str, patch: dict) -> dict | None:
        return self._patch("items", item_id, patch)

    # --- customers ------------------------------------------------------
    def list_customers(self) -> list[dict]:
        return sorted(self._all("customers"), key=lambda customer: customer["name"])

    def get_customer(self, customer_id: str) -> dict | None:
        return self._get("customers", customer_id)

    def add_customer(self, doc: dict) -> dict:
        return self._insert("customers", doc)

    def update_customer(self, customer_id: str, patch: dict) -> dict | None:
        return self._patch("customers", customer_id, patch)

    # --- invoices -------------------------------------------------------
    def list_invoices(self) -> list[dict]:
        return sorted(self._all("invoices"), key=lambda invoice: invoice["dateISO"], reverse=True)

    def sales_analytics(self, month: str) -> dict:
        from .services.analytics import summarize_analytics

        return summarize_analytics(month, self.list_invoices())

    def get_invoice(self, invoice_id: str) -> dict | None:
        return self._get("invoices", invoice_id)

    def add_invoice(self, doc: dict) -> dict:
        return self._insert("invoices", doc)

    def set_invoice_status(self, invoice_id: str, status: str) -> dict | None:
        return self._patch("invoices", invoice_id, {"status": status})

    def next_invoice_number(self, date_iso: str) -> str:
        fy = financial_year_label(date_iso)
        return f"BM/{fy}/{self._next_seq(f'invoice:{fy}'):04d}"

    # --- payments / purchases / adjustments -----------------------------
    def list_payments(self) -> list[dict]:
        return sorted(self._all("payments"), key=lambda payment: payment["dateISO"], reverse=True)

    def add_payment(self, doc: dict) -> dict:
        return self._insert("payments", doc)

    def list_purchases(self) -> list[dict]:
        return sorted(self._all("purchases"), key=lambda purchase: purchase["dateISO"], reverse=True)

    def add_purchase(self, doc: dict) -> dict:
        return self._insert("purchases", doc)

    def list_adjustments(self) -> list[dict]:
        return sorted(self._all("adjustments"), key=lambda adjustment: adjustment["dateISO"], reverse=True)

    def add_adjustment(self, doc: dict) -> dict:
        return self._insert("adjustments", doc)


class FileStore(Store):
    kind = "file"
    label = "local JSON store"

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.RLock()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            self.state = json.loads(path.read_text(encoding="utf-8"))
        else:
            self.state = {}
        self.state.setdefault("collections", {})
        self.state.setdefault("counters", {})

    def _write(self) -> None:
        temp = self.path.with_name(
            f"{self.path.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex}.tmp"
        )
        try:
            temp.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
            # Windows security scanners and open readers can briefly deny an
            # atomic replacement. Retry the replace; never expose a partial JSON file.
            for attempt in range(6):
                try:
                    temp.replace(self.path)
                    return
                except PermissionError:
                    if attempt == 5:
                        raise
                    time.sleep(0.025 * (attempt + 1))
        finally:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                log.warning("Could not remove a temporary store file")

    def _all(self, collection: str) -> list[dict]:
        with self.lock:
            return copy.deepcopy(self.state["collections"].get(collection, []))

    def _insert(self, collection: str, doc: dict) -> dict:
        with self.lock:
            self.state["collections"].setdefault(collection, []).append(copy.deepcopy(doc))
            self._write()
            return copy.deepcopy(doc)

    def _get(self, collection: str, doc_id: str) -> dict | None:
        with self.lock:
            for doc in self.state["collections"].get(collection, []):
                if doc.get("id") == doc_id:
                    return copy.deepcopy(doc)
        return None

    def _patch(self, collection: str, doc_id: str, patch: dict) -> dict | None:
        clean = {key: value for key, value in patch.items() if value is not None}
        with self.lock:
            docs = self.state["collections"].get(collection, [])
            for index, doc in enumerate(docs):
                if doc.get("id") == doc_id:
                    merged = {**doc, **clean}
                    docs[index] = merged
                    self._write()
                    return copy.deepcopy(merged)
        return None

    def _next_seq(self, key: str) -> int:
        with self.lock:
            counters = self.state["counters"]
            counters[key] = int(counters.get(key, 0)) + 1
            self._write()
            return counters[key]


class MongoStore(Store):
    kind = "mongo"
    label = "MongoDB Atlas"

    def __init__(self, uri: str, db_name: str) -> None:
        from pymongo import MongoClient

        self.client = MongoClient(uri, serverSelectionTimeoutMS=6000, tz_aware=True)
        self.client.admin.command("ping")
        self.db = self.client[db_name]
        self.db.items.create_index("nameTe")
        self.db.invoices.create_index("dateISO")
        self.db.payments.create_index("customerId")
        self.db.customers.create_index("phone")

    def sales_analytics(self, month: str) -> dict:
        """Aggregate in MongoDB instead of downloading the complete invoice archive."""
        from .services.analytics import analytics_frame

        year, month_number = (int(part) for part in month.split("-"))
        next_month = f"{year + (1 if month_number == 12 else 0):04d}-{1 if month_number == 12 else month_number + 1:02d}-01"
        rows = list(self.db.invoices.aggregate([
            {"$match": {"status": "saved", "dateISO": {"$gte": f"{month}-01", "$lt": next_month}}},
            {"$addFields": {"day": {"$substr": ["$dateISO", 0, 10]}}},
            {"$facet": {
                "summary": [{"$group": {
                    "_id": None,
                    "salesPaise": {"$sum": "$totalPaise"},
                    "cashPaise": {"$sum": {"$cond": [{"$eq": ["$paymentMode", "cash"]}, "$totalPaise", 0]}},
                    "walkInSalesPaise": {"$sum": {"$cond": [{"$eq": [{"$ifNull": ["$customerId", None]}, None]}, "$totalPaise", 0]}},
                    "walkInInvoiceCount": {"$sum": {"$cond": [{"$eq": [{"$ifNull": ["$customerId", None]}, None]}, 1, 0]}},
                    "invoiceCount": {"$sum": 1},
                }}],
                "daily": [
                    {"$group": {"_id": "$day", "salesPaise": {"$sum": "$totalPaise"}, "invoiceCount": {"$sum": 1}}},
                    {"$sort": {"_id": 1}},
                ],
                "products": [
                    {"$unwind": "$lines"},
                    {"$group": {
                        "_id": {"itemId": "$lines.itemId", "nameTe": "$lines.nameTe", "unit": "$lines.unit"},
                        "quantity": {"$sum": "$lines.qty"},
                        "salesPaise": {"$sum": "$lines.grossPaise"},
                    }},
                    {"$sort": {"salesPaise": -1, "_id.nameTe": 1}},
                ],
            }},
        ]))
        result = analytics_frame(month)
        if not rows:
            return result
        summary = rows[0]["summary"][0] if rows[0]["summary"] else {}
        for key in ("salesPaise", "cashPaise", "walkInSalesPaise", "invoiceCount", "walkInInvoiceCount"):
            result[key] = int(summary.get(key, 0))
        result["udharPaise"] = result["salesPaise"] - result["cashPaise"]
        daily = {row["date"]: row for row in result["daily"]}
        for row in rows[0]["daily"]:
            if row["_id"] in daily:
                daily[row["_id"]].update({"salesPaise": int(row["salesPaise"]), "invoiceCount": int(row["invoiceCount"])})
        result["products"] = [{**row["_id"], "quantity": row["quantity"], "salesPaise": int(row["salesPaise"])} for row in rows[0]["products"]]
        return result

    def _all(self, collection: str) -> list[dict]:
        return list(self.db[collection].find({}, {"_id": 0}))

    def _insert(self, collection: str, doc: dict) -> dict:
        self.db[collection].replace_one({"_id": doc["id"]}, {**doc, "_id": doc["id"]}, upsert=True)
        return doc

    def _get(self, collection: str, doc_id: str) -> dict | None:
        return self.db[collection].find_one({"_id": doc_id}, {"_id": 0})

    def _patch(self, collection: str, doc_id: str, patch: dict) -> dict | None:
        clean = {key: value for key, value in patch.items() if value is not None}
        if clean:
            self.db[collection].update_one({"_id": doc_id}, {"$set": clean})
        return self._get(collection, doc_id)

    def _next_seq(self, key: str) -> int:
        from pymongo import ReturnDocument

        doc = self.db.counters.find_one_and_update(
            {"_id": key},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(doc["seq"])


def _seed_history(store: Store) -> None:
    stored_items = store._all("items")
    # History plans are indexed against the canonical demo catalog order. Older
    # local stores may contain only part of that catalog, so resolve each seed
    # item by its Telugu name instead of relying on storage insertion order.
    seed_items = [
        next(item for item in stored_items if item.get("nameTe") == seed["nameTe"])
        for seed in SEED_ITEMS
    ]
    customers = store._all("customers")
    base = datetime.now(config.BUSINESS_TIMEZONE)

    for customer_index, line_plan, mode, days_ago, transcript in SEED_HISTORY:
        when = (base - timedelta(days=days_ago)).replace(hour=11, minute=20, second=0, microsecond=0)
        date_iso = when.isoformat()
        lines = []
        totals_input = []
        for item_index, qty in line_plan:
            item = seed_items[item_index]
            gross = line_gross(int(item["pricePaise"]), float(qty))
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
        customer = customers[customer_index]
        store.add_invoice(
            {
                "id": new_id(),
                "number": store.next_invoice_number(date_iso),
                "dateISO": date_iso,
                "customerId": customer["id"],
                "customerName": customer["name"],
                "lines": lines,
                "taxablePaise": totals["taxablePaise"],
                "taxPaise": totals["taxPaise"],
                "totalPaise": totals["totalPaise"],
                "paymentMode": mode,
                "status": "saved",
                "sourceTranscript": transcript,
                "createdAt": date_iso,
            }
        )

    for customer_index, amount, days_ago, note in SEED_PAYMENTS:
        when = (base - timedelta(days=days_ago)).replace(hour=18, minute=10, second=0, microsecond=0)
        customer = customers[customer_index]
        store.add_payment(
            {
                "id": new_id(),
                "customerId": customer["id"],
                "customerName": customer["name"],
                "amountPaise": amount,
                "mode": "upi" if "UPI" in note else "cash",
                "note": note,
                "dateISO": when.isoformat(),
                "createdAt": when.isoformat(),
            }
        )

    for amount, days_ago, note in SEED_PURCHASES:
        when = (base - timedelta(days=days_ago)).replace(hour=9, minute=30, second=0, microsecond=0)
        store.add_purchase(
            {
                "id": new_id(),
                "amountPaise": amount,
                "note": note,
                "dateISO": when.isoformat(),
                "createdAt": when.isoformat(),
            }
        )


def seed_all(store: Store) -> None:
    existing_items = {item.get("nameTe") for item in store._all("items")}
    for item in SEED_ITEMS:
        if item["nameTe"] not in existing_items:
            store.add_item({"id": new_id(), **item})
    existing_customers = {customer.get("name") for customer in store._all("customers")}
    for customer in SEED_CUSTOMERS:
        if customer["name"] not in existing_customers:
            store.add_customer({"id": new_id(), "createdAt": now_iso(), **customer})
    if not store._get("shop", "shop"):
        store._insert("shop", {"id": "shop", **SEED_SHOP})
    if config.SEED_DEMO_HISTORY and not store.list_invoices():
        _seed_history(store)


_store: Store | None = None
_store_lock = threading.Lock()
store_warning: str | None = None


def init_store() -> Store:
    global _store, store_warning
    with _store_lock:
        if _store is not None:
            return _store
        if config.MONGODB_URI:
            try:
                candidate = MongoStore(config.MONGODB_URI, config.MONGODB_DB)
                seed_all(candidate)
                _store = candidate
                log.info("Connected to MongoDB database %s", config.MONGODB_DB)
                return candidate
            except Exception as exc:  # noqa: BLE001 - fall back to the local store
                store_warning = f"MongoDB unavailable: {exc.__class__.__name__}"
                log.warning("%s — falling back to the local JSON store", store_warning)
        candidate = FileStore(config.STORE_FILE)
        seed_all(candidate)
        _store = candidate
        log.info("Using local JSON store at %s", config.STORE_FILE)
        return candidate
