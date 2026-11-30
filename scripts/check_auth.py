"""Check owner sign-in, the write origin guard and shop scoping.

Runs the whole API in-process against a temporary JSON store, so it never reads
the real Atlas database. Run: python scripts/check_auth.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

PASSWORD = "check-owner-password"
NEW_PASSWORD = "check-owner-password-2"
ORIGIN = {"Origin": "http://testserver"}
FOREIGN = {"Origin": "https://evil.example"}


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print(f"ok    {message}")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="bill-master-auth-") as temp_dir:
        # Set before importing the app: config reads the environment once.
        os.environ.update(
            {
                "BILL_MASTER_STORE_FILE": str(Path(temp_dir) / "store.json"),
                "MONGODB_URI": "",
                "NEBIUS_API_KEY": "",
                "SARVAM_API_KEY": "",
                "SEED_DEMO_HISTORY": "0",
                "BM_OWNER_PASSWORD": PASSWORD,
            }
        )

        from fastapi.testclient import TestClient

        from app import auth
        from app.db import init_store
        from app.main import app

        check(auth.verify_password(PASSWORD, auth.hash_password(PASSWORD)), "scrypt hash verifies the password")
        check(not auth.verify_password("nope-nope", auth.hash_password(PASSWORD)), "scrypt hash rejects a wrong password")
        check(auth.verify_session("owner.é.123.signature") is None, "a malformed session fails closed")
        try:
            auth.hash_password("short")
            raise AssertionError("a short password must be refused")
        except ValueError:
            check(True, "a short password is refused")

        with TestClient(app) as client:
            check(client.get("/api/bootstrap").status_code == 401, "bootstrap requires the owner session")
            check(client.delete("/api/auth/account").status_code == 401,
                  "account deletion requires the owner session")
            check(client.get("/api/items").status_code == 401, "catalog requires the owner session")
            check(client.get("/api/briefing/daily").status_code == 401,
                  "daily briefing requires the owner session")
            check(client.post("/api/understand", json={"transcript": "చక్కెర"}).status_code == 401,
                  "the AI parse route requires the owner session")
            check(client.get("/api/health").status_code == 200, "health stays public")
            check(client.get("/api/auth/me").json() == {
                "authenticated": False, "setupRequired": False, "signupAvailable": True,
                "legacyLoginAvailable": True,
            }, "the probe allows public signup and the original owner fallback")

            wrong = client.post("/api/auth/login", json={"password": "wrong-password"}, headers=ORIGIN)
            check(wrong.status_code == 401, "a wrong password is refused")
            cross = client.post("/api/auth/login", json={"password": PASSWORD}, headers=FOREIGN)
            check(cross.status_code == 403, "a cross-origin sign-in is refused")

            signed_in = client.post("/api/auth/login", json={"password": PASSWORD}, headers=ORIGIN)
            check(signed_in.status_code == 200, "the owner password signs in")
            cookie = signed_in.headers.get("set-cookie", "").lower()
            check("bm_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie,
                  "the session cookie is HttpOnly and SameSite=Lax")
            check(client.get("/api/auth/me").json() == {
                "authenticated": True, "setupRequired": False, "signupAvailable": True,
                "legacyLoginAvailable": True,
            }, "the probe confirms the session without closing public signup")

            boot = client.get("/api/bootstrap")
            check(boot.status_code == 200 and len(boot.json()["items"]) == 15,
                  "bootstrap returns the seeded shop after sign-in")

            customer = {"name": "పరీక్ష కస్టమర్", "phone": "9876543210"}
            rejected = client.post("/api/customers", json=customer, headers=FOREIGN)
            check(rejected.status_code == 403, "a cross-origin write is refused")

            created = client.post("/api/customers", json=customer, headers=ORIGIN)
            check(created.status_code == 200 and created.json().get("shopId") == "shop",
                  "a same-origin write is stamped with the shop id")
            wrong_scheme = client.post(
                "/api/customers", json=customer, headers={"Origin": "https://testserver"}
            )
            check(wrong_scheme.status_code == 403, "the same host with a different scheme is still cross-origin")

            store = init_store()
            stamped = store.add_item({
                "id": "caller-tagged-item", "shopId": "another-shop", "nameTe": "యజమాని వస్తువు"
            })
            check(stamped["shopId"] == "shop" and store.get_item(stamped["id"]) is not None,
                  "a caller-supplied shop id is always overwritten on scoped insert")
            patched = store.update_item(stamped["id"], {"shopId": "another-shop"})
            check(patched is not None and patched["shopId"] == "shop",
                  "a scoped patch cannot transfer record ownership")
            # Simulate a second tenant already present in the physical store;
            # _insert itself must now stamp, so bypass it for this fixture only.
            store.state["collections"].setdefault("items", []).append({
                "id": "foreign-item",
                "shopId": "another-shop",
                "nameTe": "పరాయి వస్తువు",
                "unit": "kg",
                "pricePaise": 100,
                "taxRate": 0,
                "aliases": [],
            })
            check(store.get_item("foreign-item") is None, "another shop's record cannot be read by id")
            check(
                all(item["id"] != "foreign-item" for item in client.get("/api/items").json()),
                "another shop's record never reaches the catalog",
            )

            signed_out = client.post("/api/auth/logout", headers=ORIGIN)
            check(signed_out.status_code == 200, "sign out clears the session")
            check(client.get("/api/bootstrap").status_code == 401, "the cleared cookie is refused")

            check(client.post("/api/auth/login", json={"password": PASSWORD}, headers=ORIGIN).status_code == 200,
                  "signing in again still works")
            auth.set_owner_password(NEW_PASSWORD)
            check(client.get("/api/bootstrap").status_code == 401,
                  "changing the password revokes every old session")
            check(client.post("/api/auth/login", json={"password": NEW_PASSWORD}, headers=ORIGIN).status_code == 200,
                  "the new password signs in")

            for _ in range(5):
                client.post("/api/auth/login", json={"password": "nope-nope"}, headers=ORIGIN)
            throttled = client.post("/api/auth/login", json={"password": NEW_PASSWORD}, headers=ORIGIN)
            check(throttled.status_code == 429, "repeated failures throttle sign-in")
            auth.clear_failures("testclient")
            alongside = client.post("/api/auth/signup", json={
                "email": "alongside-legacy@example.com", "password": PASSWORD,
            }, headers=ORIGIN)
            check(alongside.status_code == 200 and init_store().get_owner().get("passwordHash"),
                  "public signup works alongside the original CLI owner")

        # Exercise two public accounts in one physical store with isolated shops.
        from app import config, db
        config.OWNER_PASSWORD = ""
        config.STORE_FILE = Path(temp_dir) / "multi-user-store.json"
        db._store = None
        auth.clear_failures("testclient")
        with TestClient(app) as first, TestClient(app) as second:
            check(first.get("/api/auth/me").json() == {
                "authenticated": False, "setupRequired": False, "signupAvailable": True,
                "legacyLoginAvailable": False,
            }, "an empty store offers public email signup without a setup secret")
            check(first.post("/api/auth/signup", json={
                "email": "first@example.com", "password": PASSWORD,
            }, headers=FOREIGN).status_code == 403, "cross-origin public signup is refused")
            check(first.post("/api/auth/signup", json={
                "password": PASSWORD,
            }, headers=ORIGIN).status_code == 422, "public signup requires an email")
            check(first.post("/api/auth/signup", json={
                "email": "not-an-email", "password": PASSWORD,
            }, headers=ORIGIN).status_code == 422, "public signup validates the email address")
            check(first.post("/api/auth/signup", json={
                "email": "first@example.com", "password": "short",
            }, headers=ORIGIN).status_code == 422, "public signup enforces password strength")

            signed_up = first.post("/api/auth/signup", json={
                "email": "First@Example.com", "password": PASSWORD,
            }, headers=ORIGIN)
            check(signed_up.status_code == 200 and "bm_session=" in signed_up.headers.get("set-cookie", ""),
                  "anyone can create an account and receive an HttpOnly session")
            first_boot = first.get("/api/bootstrap")
            check(first_boot.status_code == 200
                  and first_boot.json()["items"] == []
                  and first_boot.json()["customers"] == []
                  and first_boot.json()["balances"] == {}
                  and first_boot.json()["shop"]["name"] == ""
                  and first_boot.json()["shop"]["gstin"] == "",
                  "the first public account starts with no demo profile, items, customers or balances")
            first_shop = first_boot.json()["shop"]["id"]
            first_item_response = first.post("/api/items", json={
                "nameTe": "మొదటి చక్కెర", "unit": "packet", "pricePaise": 1000, "taxRate": 5,
                "stockQty": 10, "reorderLevel": 10, "targetStock": 40,
            }, headers=ORIGIN)
            check(first_item_response.status_code == 200
                  and first_item_response.json()["shopId"] == first_shop,
                  "the first public account can add an item to its own empty catalog")
            first_item = first_item_response.json()
            first_customer = first.post("/api/customers", json={
                "name": "మొదటి ఖాతా కస్టమర్", "phone": "9876543210",
            }, headers=ORIGIN).json()
            check(first_customer["shopId"] == first_shop,
                  "the first account's writes carry its own shop id")
            check(first.post("/api/auth/signup", json={
                "email": "first@example.com", "password": "replacement-password",
            }, headers=ORIGIN).status_code == 409, "an email cannot register twice or replace its account")

            second_signup = second.post("/api/auth/signup", json={
                "email": "second@example.com", "password": NEW_PASSWORD,
            }, headers=ORIGIN)
            check(second_signup.status_code == 200, "a second person can sign up in the same application")
            second_boot = second.get("/api/bootstrap")
            second_shop = second_boot.json()["shop"]["id"]
            check(second_boot.status_code == 200 and second_shop != first_shop
                  and second_boot.json()["items"] == []
                  and second_boot.json()["customers"] == [],
                  "each public account receives a distinct empty shop")
            second_item_response = second.post("/api/items", json={
                "nameTe": "రెండో పప్పు", "unit": "packet", "pricePaise": 2000, "taxRate": 5,
                "stockQty": 20, "reorderLevel": 5, "targetStock": 30,
            }, headers=ORIGIN)
            check(second_item_response.status_code == 200
                  and second_item_response.json()["shopId"] == second_shop,
                  "the second public account can add an item to its own empty catalog")
            second_item = second_item_response.json()
            check(all(row["id"] != first_customer["id"] for row in second_boot.json()["customers"]),
                  "the second account cannot see the first account's customer")
            second_customer = second.post("/api/customers", json={
                "name": "రెండో ఖాతా కస్టమర్", "phone": "9876543211",
            }, headers=ORIGIN).json()
            check(second_customer["shopId"] == second_shop,
                  "the second account's writes carry the second shop id")
            first_customers = first.get("/api/customers").json()["customers"]
            second_customers = second.get("/api/customers").json()["customers"]
            check(any(row["id"] == first_customer["id"] for row in first_customers)
                  and all(row["id"] != second_customer["id"] for row in first_customers)
                  and any(row["id"] == second_customer["id"] for row in second_customers)
                  and all(row["id"] != first_customer["id"] for row in second_customers),
                  "simultaneous sessions see only their own customer records")
            check(second.patch(f"/api/customers/{first_customer['id']}", json={
                "name": "unauthorized overwrite",
            }, headers=ORIGIN).status_code == 404, "one account cannot patch another account's customer")
            check(second.post("/api/invoices", json={
                "customerId": None, "paymentMode": "cash", "sourceTranscript": "cross-shop check",
                "lines": [{"itemId": first_item["id"], "qty": 1}],
            }, headers=ORIGIN).status_code == 404, "one account cannot bill another account's catalog item")

            first_invoice_payload = {
                "customerId": None, "paymentMode": "cash", "sourceTranscript": "first shop sale",
                "lines": [{"itemId": first_item["id"], "qty": 1}],
            }
            second_invoice_payload = {
                "customerId": None, "paymentMode": "cash", "sourceTranscript": "second shop sale",
                "lines": [{"itemId": second_item["id"], "qty": 1}],
            }
            shared_key = {**ORIGIN, "Idempotency-Key": "shared-invoice-retry-key"}
            first_invoice = first.post("/api/invoices", json=first_invoice_payload, headers=shared_key)
            second_invoice = second.post("/api/invoices", json=second_invoice_payload, headers=shared_key)
            check(first_invoice.status_code == 200 and second_invoice.status_code == 200
                  and first_invoice.json()["invoice"]["number"] == second_invoice.json()["invoice"]["number"]
                  and first_invoice.json()["invoice"]["shopId"] == first_shop
                  and second_invoice.json()["invoice"]["shopId"] == second_shop,
                  "both shops can bill independently with isolated invoice counters")
            first_replay = first.post("/api/invoices", json=first_invoice_payload, headers=shared_key)
            second_replay = second.post("/api/invoices", json=second_invoice_payload, headers=shared_key)
            check(first_replay.json() == first_invoice.json()
                  and second_replay.json() == second_invoice.json()
                  and [row["id"] for row in first.get("/api/invoices").json()]
                  == [first_invoice.json()["invoice"]["id"]]
                  and [row["id"] for row in second.get("/api/invoices").json()]
                  == [second_invoice.json()["invoice"]["id"]],
                  "same-key HTTP replays return only each account's original invoice")

            first_query = first.post("/api/understand", json={
                "transcript": "మొదటి చక్కెర స్టాక్ ఎంత ఉంది?",
            }, headers=ORIGIN).json()
            first_stock_line = first_query["resolution"]["items"][0]
            check(first_query["intent"] == "stock_query"
                  and first_stock_line["itemId"] == first_item["id"]
                  and first_stock_line["currentStockQty"] == 9
                  and first_stock_line["soldQty"] == 1,
                  "a read-only stock query returns only the signed-in shop's current and sold quantities")
            second_query = second.post("/api/understand", json={
                "transcript": "మొదటి చక్కెర స్టాక్ ఎంత ఉంది?",
            }, headers=ORIGIN).json()
            check(second_query["resolution"]["items"][0]["itemId"] is None
                  and second_query["resolution"]["items"][0]["candidates"] == [],
                  "another account cannot resolve or read the first account's stock item")
            before_review = next(row for row in first.get("/api/items").json() if row["id"] == first_item["id"])
            recount = first.post("/api/understand", json={
                "transcript": "మొదటి చక్కెర స్టాక్ 25 ఉంచు",
            }, headers=ORIGIN).json()
            after_review = next(row for row in first.get("/api/items").json() if row["id"] == first_item["id"])
            check(recount["intent"] == "stock_recount"
                  and recount["resolution"]["items"][0]["qty"] == 25
                  and after_review["currentStockQty"] == before_review["currentStockQty"] == 9
                  and after_review["stockCountedAt"] == before_review["stockCountedAt"],
                  "parsing a physical recount does not change stock or its baseline before confirmation")
            check(second.patch(f"/api/items/{first_item['id']}", json={
                "stockQty": 99, "reorderLevel": 0, "targetStock": 1,
            }, headers=ORIGIN).status_code == 404,
                  "one account cannot change another account's stock or reorder fields")
            confirmed = first.patch(f"/api/items/{first_item['id']}", json={"stockQty": 25}, headers=ORIGIN)
            confirmed_row = next(row for row in first.get("/api/items").json() if row["id"] == first_item["id"])
            second_row = next(row for row in second.get("/api/items").json() if row["id"] == second_item["id"])
            check(confirmed.status_code == 200 and confirmed_row["currentStockQty"] == 25
                  and confirmed_row["stockCountedAt"] != before_review["stockCountedAt"]
                  and confirmed_row["reorderLevel"] == 10 and confirmed_row["targetStock"] == 40
                  and not confirmed_row["lowStock"] and confirmed_row["suggestedOrderQty"] == 15
                  and second_row["currentStockQty"] == 19
                  and second_row["soldQty"] == 1,
                  "an explicit recount starts a new baseline without changing the other account")
            first.patch(f"/api/items/{first_item['id']}", json={"stockQty": 0}, headers=ORIGIN)
            first_briefing = first.get("/api/briefing/daily").json()
            second_briefing = second.get("/api/briefing/daily").json()
            first_close = first.get("/api/summary/daily").json()
            second_close = second.get("/api/summary/daily").json()
            daily_metrics = (
                "salesPaise", "cashPaise", "udharPaise", "paymentsPaise", "outstandingPaise", "invoiceCount",
            )
            check(all(first_briefing[key] == first_close[key] for key in daily_metrics)
                  and all(second_briefing[key] == second_close[key] for key in daily_metrics)
                  and first_briefing["salesPaise"] != second_briefing["salesPaise"],
                  "each daily briefing exactly matches only its signed-in account's daily close")
            check(first_briefing["outOfStockCount"] == 1
                  and first_briefing["outOfStockItems"] == [{
                      "itemId": first_item["id"], "nameTe": first_item["nameTe"],
                      "unit": first_item["unit"], "currentStockQty": 0,
                  }]
                  and second_briefing["outOfStockCount"] == 0
                  and second_briefing["outOfStockItems"] == []
                  and first_briefing["stockAlertCount"] == 1
                  and first_briefing["stockAlertItems"][0]["itemId"] == first_item["id"]
                  and first_briefing["stockAlertItems"][0]["suggestedOrderQty"] == 40
                  and second_briefing["stockAlertCount"] == 0
                  and second_briefing["stockAlertItems"] == []
                  and second_item["nameTe"] not in first_briefing["text"]
                  and first_item["nameTe"] not in second_briefing["text"],
                  "daily briefings never expose another account's stock or reorder guidance")

            signed_out = first.post("/api/auth/logout", headers=ORIGIN)
            check(signed_out.status_code == 200 and first.get("/api/bootstrap").status_code == 401,
                  "the first public account can log out and lose protected access")
            check(first.get("/api/auth/me").json() == {
                "authenticated": False, "setupRequired": False, "signupAvailable": True,
                "legacyLoginAvailable": False,
            }, "public signup stays available after logout")
            check(second.get("/api/bootstrap").status_code == 200,
                  "logging out one account does not disturb another account's session")
            check(first.post("/api/auth/login", json={
                "email": "first@example.com", "password": "wrong-password",
            }, headers=ORIGIN).status_code == 401, "a wrong email-account password is refused")
            check(first.post("/api/auth/login", json={
                "password": PASSWORD,
            }, headers=ORIGIN).status_code == 401, "password-only login is unavailable without the legacy owner")
            later_login = first.post("/api/auth/login", json={
                "email": "FIRST@example.com", "password": PASSWORD,
            }, headers=ORIGIN)
            check(later_login.status_code == 200 and "bm_session=" in later_login.headers.get("set-cookie", ""),
                  "the public account can log in later with case-insensitive email")
            later_boot = first.get("/api/bootstrap")
            check(later_boot.status_code == 200
                  and len(later_boot.json()["items"]) == 1
                  and len(later_boot.json()["customers"]) == 1
                  and any(row["id"] == first_customer["id"] for row in later_boot.json()["customers"])
                  and all(row["id"] != second_customer["id"] for row in later_boot.json()["customers"]),
                  "later login restores only the account's own records without adding demo data")

            current = init_store()
            first_owner = current.get_owner_by_email("first@example.com")
            second_owner = current.get_owner_by_email("second@example.com")
            check(first.post("/api/shop", json={
                "name": "తొలగించే దుకాణం", "gstin": "DELETE01CHECK",
            }, headers=ORIGIN).status_code == 200, "the account has a persisted shop profile before deletion")
            with db.shop_scope(first_shop):
                current.add_payment({"id": "first-delete-payment"})
                current.add_purchase({"id": "first-delete-purchase"})
                current.add_adjustment({"id": "first-delete-adjustment"})
            deleted_session = first.cookies.get("bm_session")
            second_before = second.get("/api/bootstrap").json()
            check(first.delete("/api/auth/account", headers=FOREIGN).status_code == 403
                  and current.get_owner(first_owner["id"]) is not None,
                  "a cross-origin account deletion is refused without removing the account")

            deleted = first.delete("/api/auth/account", headers=ORIGIN)
            check(deleted.status_code == 200 and first.get("/api/bootstrap").status_code == 401,
                  "deleting an account clears its session and protected access")
            check(first.post("/api/auth/login", json={
                "email": "first@example.com", "password": PASSWORD,
            }, headers=ORIGIN).status_code == 401, "a deleted email and password can no longer sign in")
            check(deleted_session is not None and auth.verify_session(deleted_session) is None,
                  "replaying the deleted account's old cookie cannot recreate a valid session")
            second_after = second.get("/api/bootstrap").json()
            check(all(second_after[key] == second_before[key]
                      for key in ("shop", "items", "customers", "balances", "overdue", "today"))
                  and [row["id"] for row in second.get("/api/invoices").json()]
                  == [second_invoice.json()["invoice"]["id"]],
                  "deleting one account leaves the other account's session and records unchanged")
            persisted = db.FileStore(config.STORE_FILE)
            check(persisted.get_owner(first_owner["id"]) is None
                  and persisted.get_owner(second_owner["id"]) is not None
                  and all(doc.get("shopId") != first_shop
                          for collection in db.SHOP_SCOPED
                          for doc in persisted.state["collections"].get(collection, []))
                  and all(doc.get("id") != first_shop
                          for doc in persisted.state["collections"].get("shop", []))
                  and not any(key.startswith(f"invoice:{first_shop}:")
                              for key in persisted.state["counters"]),
                  "reopened storage contains none of the deleted user, profile, business records or counters")

    print("All owner auth and shop scoping checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
