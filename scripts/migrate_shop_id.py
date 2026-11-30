"""Stamp every business record with the shop id. Dry run unless --apply.

Back up first, for example:

    mongodump --uri "$MONGODB_URI" --archive=bill-master-backup.gz --gzip

Then, against the target database only:

    python scripts/migrate_shop_id.py --uri "$MONGODB_URI" --db bill_master
    python scripts/migrate_shop_id.py --uri "$MONGODB_URI" --db bill_master --apply

The migration is additive and idempotent: it only sets `shopId` where the field
is missing, refuses to run if any record already carries a different shop id,
and verifies that no untagged business record remains before it reports success.
Invoice counters keep their keys, so invoice numbers do not change.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.db import SHOP_SCOPED  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--uri", required=True, help="MongoDB URI of the target database")
    parser.add_argument("--db", default="bill_master", help="database name (default: bill_master)")
    parser.add_argument("--shop-id", default=None, help="shop id to stamp (default: app config SHOP_ID)")
    parser.add_argument("--apply", action="store_true", help="write the change; without it, dry run only")
    args = parser.parse_args()

    from pymongo import MongoClient

    if args.shop_id:
        shop_id = args.shop_id
    else:
        from app import config

        shop_id = config.SHOP_ID

    client = MongoClient(args.uri, serverSelectionTimeoutMS=6000)
    database = client[args.db]
    print(f"target {database.name} on {client.address} shop {shop_id!r}")

    plan: list[tuple[str, int, int, int]] = []
    blocked = False
    for collection in sorted(SHOP_SCOPED):
        untagged = database[collection].count_documents({"shopId": {"$exists": False}})
        foreign = database[collection].count_documents({"shopId": {"$exists": True, "$ne": shop_id}})
        total = database[collection].estimated_document_count()
        plan.append((collection, total, untagged, foreign))
        if foreign:
            blocked = True
            print(f"refuse  {collection}: {foreign} record(s) already belong to another shop")

    for collection, total, untagged, foreign in plan:
        print(f"{collection:12} total {total:6}  to stamp {untagged:6}  foreign {foreign:6}")

    if blocked:
        print("\nNothing was written: run the migration per shop instead of one database.")
        return 1
    if not args.apply:
        print("\nDry run only. Re-run with --apply after taking a backup.")
        return 0

    for collection, _total, untagged, _foreign in plan:
        if untagged:
            result = database[collection].update_many(
                {"shopId": {"$exists": False}},
                {"$set": {"shopId": shop_id}},
            )
            print(f"stamped {collection}: {result.modified_count}")

    # Match the startup guard: after writes, every record (including one added
    # concurrently) must belong to this shop, not merely have some shopId.
    remaining = {
        collection: database[collection].count_documents({"shopId": {"$ne": shop_id}})
        for collection in sorted(SHOP_SCOPED)
    }
    leftover = {name: count for name, count in remaining.items() if count}
    if leftover:
        print(f"\nFAIL records still untagged or owned by another shop: {leftover}")
        return 1
    print("\nDone: every business record carries this shop's id.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
