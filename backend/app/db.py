"""Storage layer: MongoDB Atlas via pymongo, with a JSON-file fallback."""
from __future__ import annotations

import copy
import hashlib
import json
import re
from contextlib import contextmanager
from contextvars import ContextVar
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

# The original CLI owner keeps this stable id; browser signups receive UUIDs.
OWNER_ID = "owner"
# Business collections are tagged with the account's shop id. Shop profile,
# user, and counter documents use their own ids and stay globally addressable.
SHOP_SCOPED = frozenset({
    "items", "customers", "invoices", "payments", "purchases", "adjustments", "stockPurchases",
    "reminders",
})
_shop_context: ContextVar[str | None] = ContextVar("bill_master_shop_id", default=None)


@contextmanager
def shop_scope(shop_id: str):
    """Bind storage calls to one account's shop for the current request/task."""
    token = _shop_context.set(shop_id)
    try:
        yield
    finally:
        _shop_context.reset(token)


class ShopMigrationRequired(RuntimeError):
    """The configured MongoDB still has records outside this deployment's shop."""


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

    @property
    def shop_id(self) -> str:
        """Every scoped read and write is filtered by the current account's shop."""
        return _shop_context.get() or config.SHOP_ID

    def _scoped(self, collection: str) -> bool:
        return collection in SHOP_SCOPED

    # --- primitives -----------------------------------------------------
    def _all(self, collection: str) -> list[dict]:
        raise NotImplementedError

    def _insert(self, collection: str, doc: dict) -> dict:
        raise NotImplementedError

    def _insert_once(self, collection: str, doc: dict) -> dict:
        raise NotImplementedError

    def _get(self, collection: str, doc_id: str) -> dict | None:
        raise NotImplementedError

    def _patch(self, collection: str, doc_id: str, patch: dict) -> dict | None:
        raise NotImplementedError

    def _delete(self, collection: str, doc_id: str) -> bool:
        raise NotImplementedError

    def _next_seq(self, key: str) -> int:
        raise NotImplementedError

    def _create_once(self, collection: str, doc: dict, key: str | None) -> dict:
        if key is None:
            return self._insert(collection, doc)
        digest = hashlib.sha256(
            f"{self.shop_id}\0{collection}\0{key}".encode("utf-8")
        ).hexdigest()
        return self._insert_once(collection, {**doc, "id": digest})

    # --- shop -----------------------------------------------------------
    def _default_shop(self) -> dict:
        if self.shop_id == config.SHOP_ID:
            return {"id": self.shop_id, **SEED_SHOP}
        return {
            "id": self.shop_id,
            "name": "",
            "gstin": "",
            "phone": "",
            "address": "",
            "showGst": True,
        }

    def get_shop(self) -> dict:
        return self._get("shop", self.shop_id) or self._default_shop()

    def save_shop(self, patch: dict) -> dict:
        if not self._get("shop", self.shop_id):
            self._insert("shop", self._default_shop())
        return self._patch("shop", self.shop_id, patch) or self.get_shop()

    # --- owner ----------------------------------------------------------
    def get_owner(self, owner_id: str = OWNER_ID) -> dict | None:
        return self._get("users", owner_id)

    def get_owner_by_email(self, email: str) -> dict | None:
        return next((owner for owner in self._all("users") if owner.get("email") == email), None)

    def has_owners(self) -> bool:
        return bool(self._all("users"))

    def save_owner(self, doc: dict) -> dict:
        return self._insert("users", doc)

    def update_owner(self, patch: dict, owner_id: str = OWNER_ID) -> dict | None:
        return self._patch("users", owner_id, patch)

    def delete_account(self, owner_id: str) -> None:
        """Permanently remove one owner and every record in its current shop."""
        raise NotImplementedError

    def _counter_prefix(self) -> str:
        return "invoice:" if self.shop_id == config.SHOP_ID else f"invoice:{self.shop_id}:"

    def _counter_pattern(self) -> str:
        return f"^{re.escape(self._counter_prefix())}[^:]+$"

    # --- items ----------------------------------------------------------
    def list_items(self) -> list[dict]:
        return sorted(self._all("items"), key=lambda item: item["nameTe"])

    def get_item(self, item_id: str) -> dict | None:
        return self._get("items", item_id)

    def add_item(self, doc: dict) -> dict:
        return self._insert("items", doc)

    def update_item(self, item_id: str, patch: dict) -> dict | None:
        return self._patch("items", item_id, patch)

    def delete_item(self, item_id: str) -> bool:
        return self._delete("items", item_id)

    # --- customers ------------------------------------------------------
    def list_customers(self) -> list[dict]:
        return sorted(self._all("customers"), key=lambda customer: customer["name"])

    def get_customer(self, customer_id: str) -> dict | None:
        return self._get("customers", customer_id)

    def add_customer(self, doc: dict) -> dict:
        return self._insert("customers", doc)

    def update_customer(self, customer_id: str, patch: dict) -> dict | None:
        return self._patch("customers", customer_id, patch)

    def delete_customer(self, customer_id: str) -> bool:
        return self._delete("customers", customer_id)

    # --- invoices -------------------------------------------------------
    def list_invoices(self) -> list[dict]:
        return sorted(self._all("invoices"), key=lambda invoice: invoice["dateISO"], reverse=True)

    def sales_analytics(self, month: str) -> dict:
        from .services.analytics import summarize_analytics

        return summarize_analytics(month, self.list_invoices())

    def get_invoice(self, invoice_id: str) -> dict | None:
        return self._get("invoices", invoice_id)

    def add_invoice(self, doc: dict, idempotency_key: str | None = None) -> dict:
        return self._create_once("invoices", doc, idempotency_key)

    def set_invoice_status(self, invoice_id: str, status: str) -> dict | None:
        return self._patch("invoices", invoice_id, {"status": status})

    def next_invoice_number(self, date_iso: str) -> str:
        fy = financial_year_label(date_iso)
        # Preserve the original shop's existing counter; new shops start at 1.
        key = f"{self._counter_prefix()}{fy}"
        return f"BM/{fy}/{self._next_seq(key):04d}"

    # --- payments / purchases / adjustments -----------------------------
    def list_payments(self) -> list[dict]:
        return sorted(self._all("payments"), key=lambda payment: payment["dateISO"], reverse=True)

    def add_payment(self, doc: dict, idempotency_key: str | None = None) -> dict:
        return self._create_once("payments", doc, idempotency_key)

    def list_purchases(self) -> list[dict]:
        return sorted(self._all("purchases"), key=lambda purchase: purchase["dateISO"], reverse=True)

    def add_purchase(self, doc: dict, idempotency_key: str | None = None) -> dict:
        return self._create_once("purchases", doc, idempotency_key)

    def list_stock_purchases(self) -> list[dict]:
        return sorted(
            self._all("stockPurchases"), key=lambda receipt: receipt["dateISO"], reverse=True
        )

    def add_stock_purchase(self, doc: dict, idempotency_key: str | None = None) -> dict:
        return self._create_once("stockPurchases", doc, idempotency_key)

    def list_adjustments(self) -> list[dict]:
        return sorted(self._all("adjustments"), key=lambda adjustment: adjustment["dateISO"], reverse=True)

    def add_adjustment(self, doc: dict, idempotency_key: str | None = None) -> dict:
        return self._create_once("adjustments", doc, idempotency_key)

    # --- payment reminders ------------------------------------------------
    def list_reminders(self) -> list[dict]:
        return sorted(self._all("reminders"), key=lambda reminder: reminder["dateISO"], reverse=True)

    def add_reminder(self, doc: dict, idempotency_key: str | None = None) -> dict:
        return self._create_once("reminders", doc, idempotency_key)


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
        self._stamp_legacy()

    def _stamp_legacy(self) -> None:
        """A local store written before shop scoping keeps its records visible."""
        changed = False
        for collection in SHOP_SCOPED:
            for doc in self.state["collections"].get(collection, []):
                if not doc.get("shopId"):
                    doc["shopId"] = self.shop_id
                    changed = True
        if changed:
            self._write()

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
            rows = copy.deepcopy(self.state["collections"].get(collection, []))
        if self._scoped(collection):
            return [doc for doc in rows if doc.get("shopId") == self.shop_id]
        return rows

    def _insert(self, collection: str, doc: dict) -> dict:
        if self._scoped(collection):
            doc = {**doc, "shopId": self.shop_id}
        with self.lock:
            self.state["collections"].setdefault(collection, []).append(copy.deepcopy(doc))
            self._write()
            return copy.deepcopy(doc)

    def _insert_once(self, collection: str, doc: dict) -> dict:
        with self.lock:
            existing = self._get(collection, doc["id"])
            if existing is not None:
                return existing
            return self._insert(collection, doc)

    def _get(self, collection: str, doc_id: str) -> dict | None:
        with self.lock:
            for doc in self.state["collections"].get(collection, []):
                if doc.get("id") != doc_id:
                    continue
                if self._scoped(collection) and doc.get("shopId") != self.shop_id:
                    continue
                return copy.deepcopy(doc)
        return None

    def _patch(self, collection: str, doc_id: str, patch: dict) -> dict | None:
        clean = dict(patch)
        if self._scoped(collection):
            clean["shopId"] = self.shop_id
        with self.lock:
            docs = self.state["collections"].get(collection, [])
            for index, doc in enumerate(docs):
                if doc.get("id") != doc_id:
                    continue
                if self._scoped(collection) and doc.get("shopId") != self.shop_id:
                    continue
                merged = {**doc, **clean}
                docs[index] = merged
                self._write()
                return copy.deepcopy(merged)
        return None

    def _delete(self, collection: str, doc_id: str) -> bool:
        with self.lock:
            docs = self.state["collections"].get(collection, [])
            for index, doc in enumerate(docs):
                if doc.get("id") != doc_id:
                    continue
                if self._scoped(collection) and doc.get("shopId") != self.shop_id:
                    continue
                docs.pop(index)
                self._write()
                return True
        return False

    def _next_seq(self, key: str) -> int:
        with self.lock:
            counters = self.state["counters"]
            counters[key] = int(counters.get(key, 0)) + 1
            self._write()
            return counters[key]

    def delete_account(self, owner_id: str) -> None:
        shop_id = self.shop_id
        counter_pattern = self._counter_pattern()
        with self.lock:
            collections = self.state["collections"]
            for collection in SHOP_SCOPED:
                collections[collection] = [
                    doc for doc in collections.get(collection, []) if doc.get("shopId") != shop_id
                ]
            collections["shop"] = [
                doc for doc in collections.get("shop", []) if doc.get("id") != shop_id
            ]
            collections["users"] = [
                doc for doc in collections.get("users", []) if doc.get("id") != owner_id
            ]
            self.state["counters"] = {
                key: value for key, value in self.state["counters"].items()
                if not re.match(counter_pattern, key)
            }
            # All JSON changes share one lock and one atomic file replacement.
            self._write()


class MongoStore(Store):
    kind = "mongo"
    label = "MongoDB Atlas"

    def __init__(self, uri: str, db_name: str) -> None:
        from pymongo import MongoClient

        self.client = MongoClient(uri, serverSelectionTimeoutMS=6000, tz_aware=True)
        self.client.admin.command("ping")
        self.db = self.client[db_name]
        # Legacy untagged rows are ambiguous and must be migrated before boot.
        # Rows belonging to other shops are valid in a multi-user database.
        pending = [
            collection
            for collection in sorted(SHOP_SCOPED)
            if self.db[collection].find_one({"shopId": {"$exists": False}}, {"_id": 1})
            or self.db[collection].find_one({"shopId": None}, {"_id": 1})
            or self.db[collection].find_one({"shopId": ""}, {"_id": 1})
        ]
        if pending:
            raise ShopMigrationRequired(
                "MongoDB shopId migration required before startup for: "
                + ", ".join(pending)
                + ". No data was written. Back up the database, then run "
                "scripts/migrate_shop_id.py with --apply."
            )
        self.db.items.create_index("nameTe")
        self.db.invoices.create_index("dateISO")
        self.db.invoices.create_index([("shopId", 1), ("dateISO", -1)])
        self.db.invoices.create_index([("shopId", 1), ("paymentMode", 1), ("dateISO", -1)])
        self.db.payments.create_index("customerId")
        self.db.customers.create_index("phone")
        self.db.customers.create_index([("shopId", 1), ("phone", 1)])
        self.db.users.create_index("email", unique=True, sparse=True)

    def get_owner_by_email(self, email: str) -> dict | None:
        return self.db.users.find_one({"email": email}, {"_id": 0})

    def sales_analytics(self, month: str) -> dict:
        """Aggregate in MongoDB instead of downloading the complete invoice archive."""
        from .services.analytics import analytics_frame

        year, month_number = (int(part) for part in month.split("-"))
        next_month = f"{year + (1 if month_number == 12 else 0):04d}-{1 if month_number == 12 else month_number + 1:02d}-01"
        rows = list(self.db.invoices.aggregate([
            {"$match": {
                "status": "saved",
                "shopId": self.shop_id,
                "dateISO": {"$gte": f"{month}-01", "$lt": next_month},
            }},
            {"$addFields": {"day": {"$substr": ["$dateISO", 0, 10]}}},
            {"$facet": {
                "summary": [{"$group": {
                    "_id": None,
                    "salesPaise": {"$sum": "$totalPaise"},
                    "cashPaise": {"$sum": {"$cond": [{"$eq": ["$paymentMode", "cash"]}, "$totalPaise", 0]}},
                    "walkInSalesPaise": {"$sum": {"$cond": [{"$eq": [{"$ifNull": ["$customerId", None]}, None]}, "$totalPaise", 0]}},
                    "walkInInvoiceCount": {"$sum": {"$cond": [{"$eq": [{"$ifNull": ["$customerId", None]}, None]}, 1, 0]}},
                    "invoiceCount": {"$sum": 1},
                    "taxPaise": {"$sum": {"$ifNull": ["$taxPaise", 0]}},
                }}],
                "customers": [
                    {"$group": {
                        "_id": {"customerId": "$customerId", "customerName": "$customerName"},
                        "salesPaise": {"$sum": "$totalPaise"},
                        "invoiceCount": {"$sum": 1},
                    }},
                    {"$sort": {"salesPaise": -1, "_id.customerName": 1}},
                    {"$limit": 8},
                ],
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
        for key in ("salesPaise", "cashPaise", "walkInSalesPaise", "invoiceCount", "walkInInvoiceCount", "taxPaise"):
            result[key] = int(summary.get(key, 0))
        result["udharPaise"] = result["salesPaise"] - result["cashPaise"]
        daily = {row["date"]: row for row in result["daily"]}
        for row in rows[0]["daily"]:
            if row["_id"] in daily:
                daily[row["_id"]].update({"salesPaise": int(row["salesPaise"]), "invoiceCount": int(row["invoiceCount"])})
        result["products"] = [{**row["_id"], "quantity": row["quantity"], "salesPaise": int(row["salesPaise"])} for row in rows[0]["products"]]
        result["customers"] = [
            {
                "customerId": row["_id"].get("customerId"),
                "customerName": row["_id"].get("customerName") or "వాక్-ఇన్",
                "salesPaise": int(row["salesPaise"]),
                "invoiceCount": int(row["invoiceCount"]),
            }
            for row in rows[0].get("customers", [])
        ]
        return result

    def _filter(self, collection: str) -> dict:
        return {"shopId": self.shop_id} if self._scoped(collection) else {}

    def _all(self, collection: str) -> list[dict]:
        return list(self.db[collection].find(self._filter(collection), {"_id": 0}))

    def _insert(self, collection: str, doc: dict) -> dict:
        if self._scoped(collection):
            doc = {**doc, "shopId": self.shop_id}
        query = {"_id": doc["id"], **self._filter(collection)}
        self.db[collection].replace_one(query, {**doc, "_id": doc["id"]}, upsert=True)
        return doc

    def _insert_once(self, collection: str, doc: dict) -> dict:
        from pymongo import ReturnDocument

        if self._scoped(collection):
            doc = {**doc, "shopId": self.shop_id}
        stored = self.db[collection].find_one_and_update(
            {"_id": doc["id"], **self._filter(collection)},
            {"$setOnInsert": {**doc, "_id": doc["id"]}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        stored.pop("_id", None)
        return stored

    def _get(self, collection: str, doc_id: str) -> dict | None:
        query = {"_id": doc_id, **self._filter(collection)}
        return self.db[collection].find_one(query, {"_id": 0})

    def _patch(self, collection: str, doc_id: str, patch: dict) -> dict | None:
        clean = dict(patch)
        if self._scoped(collection):
            clean["shopId"] = self.shop_id
        if clean:
            self.db[collection].update_one({"_id": doc_id, **self._filter(collection)}, {"$set": clean})
        return self._get(collection, doc_id)

    def _delete(self, collection: str, doc_id: str) -> bool:
        result = self.db[collection].delete_one({"_id": doc_id, **self._filter(collection)})
        return bool(result.deleted_count)

    def _next_seq(self, key: str) -> int:
        from pymongo import ReturnDocument

        doc = self.db.counters.find_one_and_update(
            {"_id": key},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(doc["seq"])

    def delete_account(self, owner_id: str) -> None:
        shop_id = self.shop_id
        # Keep the user until all business deletes succeed so storage failures
        # do not silently sign out an account whose cleanup was incomplete.
        for collection in SHOP_SCOPED:
            self.db[collection].delete_many({"shopId": shop_id})
        self.db.shop.delete_one({"_id": shop_id})
        self.db.counters.delete_many({"_id": {"$regex": self._counter_pattern()}})
        self.db.users.delete_one({"_id": owner_id})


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
    if not store._get("shop", store.shop_id):
        store._insert("shop", {"id": store.shop_id, **SEED_SHOP})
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
            except ShopMigrationRequired:
                # Never disguise an unmigrated Atlas database as a file-store
                # outage: boot must stop before seed or owner writes can occur.
                raise
            except Exception as exc:  # noqa: BLE001 - fall back to the local store
                store_warning = f"MongoDB unavailable: {exc.__class__.__name__}"
                log.warning("%s — falling back to the local JSON store", store_warning)
        candidate = FileStore(config.STORE_FILE)
        seed_all(candidate)
        _store = candidate
        log.info("Using local JSON store at %s", config.STORE_FILE)
        return candidate
