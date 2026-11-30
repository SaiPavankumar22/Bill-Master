"""Regression checks for account-scoped financial-write idempotency.

Uses an isolated JSON store and no external providers.
"""
from __future__ import annotations

import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import db  # noqa: E402
from app.models import InvoiceIn, InvoiceLineIn, PaymentIn, PurchaseIn  # noqa: E402
from app.routes import invoices, records  # noqa: E402
from app.services import billing  # noqa: E402


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print(f"ok    {message}")


with tempfile.TemporaryDirectory(prefix="bill-master-idempotency-") as temp_dir:
    store = db.FileStore(Path(temp_dir) / "store.json")
    original_demo_flag = db.config.SEED_DEMO_HISTORY
    db.config.SEED_DEMO_HISTORY = False
    try:
        db.seed_all(store)
    finally:
        db.config.SEED_DEMO_HISTORY = original_demo_flag

    billing.store = lambda: store  # type: ignore[assignment]
    invoices.store = billing.store  # type: ignore[assignment]
    records.store = billing.store  # type: ignore[assignment]
    customer = store.list_customers()[0]
    item = store.list_items()[0]

    invoice_payload = InvoiceIn(
        customer_id=customer["id"], payment_mode="udhar",
        lines=[InvoiceLineIn(item_id=item["id"], qty=2)],
        source_transcript="idempotency regression",
    )
    payment_payload = PaymentIn(
        customer_id=customer["id"], amount_paise=500, mode="cash", note="retry check",
    )
    purchase_payload = PurchaseIn(amount_paise=700, note="retry check")

    def exercise(label: str, method_name: str, call, count, document):
        rapid_key = f"{label}-rapid-retry"
        before = count()
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(call, rapid_key) for _ in range(8)]
            results = [future.result() for future in futures]
        check(all(result == results[0] for result in results) and count() == before + 1,
              f"{label}: eight rapid retries return one original response and write one record")

        timeout_key = f"{label}-timeout-after-write"
        original = getattr(store, method_name)
        written = []

        def fail_after_write(doc, key=None):
            written.append(original(doc, key))
            raise TimeoutError("simulated response loss after the committed write")

        before_timeout = count()
        setattr(store, method_name, fail_after_write)
        try:
            call(timeout_key)
            raise AssertionError(f"{label}: the simulated timeout was not raised")
        except TimeoutError:
            pass
        finally:
            setattr(store, method_name, original)

        replayed = call(timeout_key)
        check(len(written) == 1 and count() == before_timeout + 1
              and document(replayed) == written[0],
              f"{label}: a timeout-after-write retry returns the committed document without duplicating it")
        return results[0]

    invoice_result = exercise(
        "invoice", "add_invoice",
        lambda key: invoices.create_invoice(invoice_payload, key),
        lambda: len(store.list_invoices()), lambda result: result["invoice"],
    )
    payment_result = exercise(
        "payment", "add_payment",
        lambda key: records.create_payment(payment_payload, key),
        lambda: len(store.list_payments()), lambda result: result["payment"],
    )
    purchase_result = exercise(
        "purchase", "add_purchase",
        lambda key: records.create_purchase(purchase_payload, key),
        lambda: len(store.list_purchases()), lambda result: result,
    )

    check(len({invoice_result["invoice"]["id"], payment_result["payment"]["id"], purchase_result["id"]}) == 3,
          "the same key cannot collide across invoice, payment and purchase operations")

    records.create_payment(
        PaymentIn(customer_id=customer["id"], amount_paise=25, mode="cash"),
        "payment-later-unrelated-write",
    )
    replayed_payment = records.create_payment(payment_payload, "payment-rapid-retry")
    check(replayed_payment == payment_result,
          "a payment replay preserves its original balance snapshot after later ledger writes")

print("All financial-write idempotency checks passed")
