"""Exercise the optional Nebius and Mongo adapters without external services."""
from __future__ import annotations

import asyncio
import base64
import json
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import auth, config, db  # noqa: E402
from app.services import nebius, sarvam  # noqa: E402
from app.models import SpeakIn  # noqa: E402
from app.routes import speech  # noqa: E402
from app.db import FileStore, MongoStore, ShopMigrationRequired  # noqa: E402
from app.seed import SEED_CUSTOMERS, SEED_ITEMS  # noqa: E402


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)
    print(f"ok    {message}")


items = [{"id": "sugar", **SEED_ITEMS[4]}]
customers = [{"id": "ramesh", "name": "రమేష్", "phone": "9848012345"}]
ai_content = json.dumps(
    {
        "intent": "new_bill",
        "customer": "రమేష్",
        "items": [{"name": "చక్కెర", "qty": 2, "unit": "kg"}],
        "payment_mode": "udhar",
        "amount": None,
        "confidence": {"customer": 0.9, "items": 0.95, "payment_mode": 0.92, "qty": 0.9},
    },
    ensure_ascii=False,
)


class FakeResponse:
    def __init__(self, status: int, content: str = ai_content) -> None:
        self.status_code = status
        self.content = content

    def json(self) -> dict:
        return {"choices": [{"message": {"content": self.content}}]}


class FakeAiClient:
    responses: list[FakeResponse] = []
    requests: list[dict] = []

    def __init__(self, *args, **kwargs) -> None:
        self.responses = type(self).responses

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def post(self, url: str, *, headers: dict, json: dict) -> FakeResponse:
        type(self).requests.append({"url": url, "headers": headers, "body": json})
        return self.responses.pop(0)


original_ai_key = config.NEBIUS_API_KEY
try:
    config.NEBIUS_API_KEY = "test-key"
    FakeAiClient.requests = []
    FakeAiClient.responses = [FakeResponse(200)]
    with patch.object(nebius.httpx, "Client", FakeAiClient):
        understood = nebius.ai_understand(
            "రమేష్ గారికి రెండు కిలోల చక్కెర బాకీలో వేయండి", items, customers
        )
    request = FakeAiClient.requests[0]
    check(understood is not None and understood["source"] == "nebius"
          and understood["items"][0]["qty"] == 2,
          "Nebius response validates and normalizes into the app shape")
    check(request["body"]["response_format"]["type"] == "json_schema"
          and request["body"]["response_format"]["json_schema"]["strict"] is True,
          "Nebius receives the strict JSON schema request")
    zero_recount = nebius._normalise(nebius.AIResult.model_validate({
        "intent": "stock_recount", "customer": None,
        "items": [{"name": "చక్కెర", "qty": 0, "unit": "packet"}],
        "payment_mode": None, "amount": None, "stockQuery": None,
        "confidence": {"customer": 0, "items": 0.95, "payment_mode": 0, "qty": 0.95},
    }))
    check(zero_recount["intent"] == "stock_recount" and zero_recount["items"][0]["qty"] == 0,
          "Nebius normalization preserves a zero physical-stock recount")
    context = request["body"]["messages"][0]["content"]
    check("రమేష్" in context and "9848012345" not in context
          and request["headers"]["Authorization"] == "Bearer test-key",
          "Nebius context contains customer names but excludes customer phone numbers")

    FakeAiClient.requests = []
    FakeAiClient.responses = [FakeResponse(503), FakeResponse(503)]
    with patch.object(nebius.httpx, "Client", FakeAiClient):
        failed = nebius.ai_understand("anything", items, customers)
    check(failed is None and len(FakeAiClient.requests) == 2
          and FakeAiClient.requests[0]["body"]["response_format"]["type"] == "json_schema"
          and FakeAiClient.requests[1]["body"]["response_format"]["type"] == "json_object",
          "Nebius retries without strict schema then returns to the local-parser fallback")
finally:
    config.NEBIUS_API_KEY = original_ai_key


class FakeSttResponse:
    def __init__(self, status: int, payload: dict | None) -> None:
        self.status_code = status
        self.payload = payload

    def json(self):
        return self.payload


class FakeSttClient:
    responses: list[FakeSttResponse] = []
    requests: list[dict] = []

    def __init__(self, *args, **kwargs) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def post(self, url: str, *, headers: dict, data: dict, files: dict) -> FakeSttResponse:
        type(self).requests.append({"url": url, "headers": headers, "data": data, "files": files})
        return type(self).responses.pop(0)


original_stt_key = config.SARVAM_API_KEY
try:
    config.SARVAM_API_KEY = "stt-key"
    terms = sarvam.keyterms_for(
        [
            {"nameTe": "చక్కెర", "nameEn": "Sugar", "aliases": ["షుగర్", "Sugar"]},
            {"nameTe": "బియ్యం", "nameEn": "", "aliases": ["రైస్"]},
        ],
        [{"name": "రమేష్"}],
    )
    check(terms[:3] == ["చక్కెర", "Sugar", "బియ్యం"] and terms.count("Sugar") == 1
          and "రమేష్" in terms,
          "speech keyterms carry catalog and customer names without duplicates")
    long_term = sarvam.keyterms_for([{"nameTe": "ప" * 70, "nameEn": "", "aliases": []}], [])
    many_terms = sarvam.keyterms_for(
        [{"nameTe": f"వస్తువు {index}", "nameEn": "", "aliases": []} for index in range(80)], []
    )
    check(len(long_term[0]) == sarvam.MAX_KEYTERM_CHARS and len(many_terms) == 50,
          "speech keyterms respect Sarvam's 64-character and 50-term limits")

    FakeSttClient.requests = []
    FakeSttClient.responses = [
        FakeSttResponse(200, {"transcript": "  రమేష్‌కి రెండు కిలోల చక్కెర  ", "language_code": "te-IN"})
    ]
    with patch.object(sarvam.httpx, "Client", FakeSttClient):
        heard = sarvam.transcribe(b"webm-bytes", "audio/webm;codecs=opus", terms)
    request = FakeSttClient.requests[0]
    check(heard is not None and heard["transcript"] == "రమేష్‌కి రెండు కిలోల చక్కెర"
          and heard["provider"] == "sarvam" and heard["language"] == "te-IN",
          "Sarvam transcript validates and trims into the app shape")
    check(request["url"] == "https://api.sarvam.ai/speech-to-text"
          and request["headers"]["api-subscription-key"] == "stt-key"
          and request["data"]["model"] == "saaras:v4"
          and request["data"]["mode"] == "transcribe"
          and request["data"]["language_code"] == "te-IN"
          and "చక్కెర" in json.loads(request["data"]["keyterms"])
          and request["files"]["file"][2] == "audio/webm",
          "Sarvam receives saaras:v4 with Telugu keyterms and the real audio MIME type")

    FakeSttClient.responses = [FakeSttResponse(401, {"error": {"message": "bad key"}})]
    with patch.object(sarvam.httpx, "Client", FakeSttClient):
        denied = sarvam.transcribe(b"webm-bytes", "audio/webm", terms)
    FakeSttClient.responses = [FakeSttResponse(200, {"transcript": "   "})]
    with patch.object(sarvam.httpx, "Client", FakeSttClient):
        silent = sarvam.transcribe(b"webm-bytes", "audio/webm", terms)
    check(denied is None and silent is None,
          "Sarvam errors and empty transcripts return no bill instead of guessing")

    class FakeTtsClient:
        responses: list[FakeSttResponse] = []
        requests: list[dict] = []

        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url: str, *, headers: dict, json: dict) -> FakeSttResponse:
            type(self).requests.append({"url": url, "headers": headers, "body": json})
            return type(self).responses.pop(0)

    wav = b"RIFF-test-WAV"
    FakeTtsClient.requests = []
    FakeTtsClient.responses = [FakeSttResponse(200, {"audios": [base64.b64encode(wav).decode()]})]
    with patch.object(sarvam.httpx, "Client", FakeTtsClient):
        spoken = sarvam.synthesize("బిల్లు సేవ్ అయింది")
    request = FakeTtsClient.requests[0]
    check(spoken == wav, "Sarvam Bulbul base64 audio is decoded into WAV bytes")
    check(request["url"] == "https://api.sarvam.ai/text-to-speech"
          and request["headers"]["api-subscription-key"] == "stt-key"
          and request["body"] == {
              "text": "బిల్లు సేవ్ అయింది", "language_code": "te-IN", "speaker": "shubh",
              "model": "bulbul:v3", "enable_preprocessing": True, "output_audio_codec": "wav",
          },
          "Sarvam Bulbul receives Telugu text, model, speaker and WAV output settings")
    FakeTtsClient.responses = [FakeSttResponse(401, {})]
    with patch.object(sarvam.httpx, "Client", FakeTtsClient):
        denied_audio = sarvam.synthesize("పరీక్ష")
    FakeTtsClient.responses = [FakeSttResponse(200, {"audios": []})]
    with patch.object(sarvam.httpx, "Client", FakeTtsClient):
        empty_audio = sarvam.synthesize("పరీక్ష")
    check(denied_audio is None and empty_audio is None,
          "Sarvam speech-generation failures stay silent instead of using browser speech")
    original_tts_enabled = config.TTS_ENABLED
    config.TTS_ENABLED = True
    try:
        with patch.object(sarvam, "synthesize", return_value=wav):
            api_audio = asyncio.run(speech.speak(SpeakIn(text="బిల్లు సేవ్ అయింది")))
        check(api_audio.body == wav and api_audio.media_type == "audio/wav"
              and api_audio.headers["cache-control"] == "no-store",
              "authenticated speech route returns non-cached WAV audio")
    finally:
        config.TTS_ENABLED = original_tts_enabled
finally:
    config.SARVAM_API_KEY = original_stt_key


class FakeCollection:
    def __init__(self) -> None:
        self.documents: dict[str, dict] = {}
        self.indexes: list[str] = []

    def create_index(self, field, **kwargs) -> None:
        self.indexes.append(field)

    @staticmethod
    def _matches(doc: dict, query: dict) -> bool:
        for key, expected in query.items():
            actual = doc.get(key)
            if isinstance(expected, dict):
                if "$ne" in expected and actual == expected["$ne"]:
                    return False
                if "$exists" in expected and (key in doc) != expected["$exists"]:
                    return False
                if "$regex" in expected and not re.match(expected["$regex"], str(actual or "")):
                    return False
            elif actual != expected:
                return False
        return True

    def delete_many(self, query: dict) -> None:
        for key in [key for key, doc in self.documents.items() if self._matches(doc, query)]:
            del self.documents[key]

    def delete_one(self, query: dict) -> None:
        key = next((key for key, doc in self.documents.items() if self._matches(doc, query)), None)
        if key is not None:
            del self.documents[key]

    def find(self, query: dict, projection: dict) -> list[dict]:
        return [self._project(doc, projection) for doc in self.documents.values() if self._matches(doc, query)]

    def find_one(self, query: dict, projection: dict | None = None) -> dict | None:
        doc = next((doc for doc in self.documents.values() if self._matches(doc, query)), None)
        return self._project(doc, projection or {}) if doc else None

    @staticmethod
    def _project(doc: dict, projection: dict) -> dict:
        result = dict(doc)
        if projection.get("_id") == 0:
            result.pop("_id", None)
        return result

    def replace_one(self, query: dict, replacement: dict, upsert: bool = False) -> None:
        matching_id = next((key for key, doc in self.documents.items() if self._matches(doc, query)), None)
        if matching_id is not None:
            self.documents[matching_id] = dict(replacement)
        elif upsert:
            if query["_id"] in self.documents:
                raise RuntimeError("simulated duplicate _id")
            self.documents[query["_id"]] = dict(replacement)

    def update_one(self, query: dict, update: dict) -> None:
        doc = next((doc for doc in self.documents.values() if self._matches(doc, query)), None)
        if doc:
            doc.update(update.get("$set", {}))
            for key, value in update.get("$inc", {}).items():
                doc[key] = int(doc.get(key, 0)) + value

    def find_one_and_update(self, query: dict, update: dict, upsert: bool, return_document):
        doc = next((doc for doc in self.documents.values() if self._matches(doc, query)), None)
        if doc is None:
            if not upsert:
                return None
            doc = {"_id": query["_id"], **update.get("$setOnInsert", {})}
            self.documents[query["_id"]] = doc
        for key, value in update.get("$inc", {}).items():
            doc[key] = int(doc.get(key, 0)) + value
        return dict(doc)


class FakeDatabase:
    def __init__(self) -> None:
        self.collections: dict[str, FakeCollection] = {}

    def __getitem__(self, name: str) -> FakeCollection:
        return self.collections.setdefault(name, FakeCollection())

    def __getattr__(self, name: str) -> FakeCollection:
        if name.startswith("__"):
            raise AttributeError(name)
        return self[name]


class FakeMongoClient:
    database: FakeDatabase | None = None

    def __init__(self, uri: str, **kwargs) -> None:
        self.db = type(self).database or FakeDatabase()
        self.admin = self

    def command(self, name: str) -> dict:
        return {"ok": 1}

    def __getitem__(self, name: str) -> FakeDatabase:
        return self.db


with patch("pymongo.MongoClient", FakeMongoClient):
    mongo = MongoStore("mongodb://fake", "test")
    mongo.add_item({"id": "sugar", "nameTe": "చక్కెర", "shopId": "caller-shop"})
    mongo.add_invoice({"id": "bill-1", "number": "BM/26-27/0001"})
    mongo.set_invoice_status("bill-1", "void")
    first = mongo.next_invoice_number("2026-11-29T10:00:00+05:30")
    second = mongo.next_invoice_number("2026-11-29T10:00:01+05:30")
    check(mongo.kind == "mongo" and mongo.get_item("sugar")["nameTe"] == "చక్కెర"
          and mongo.get_item("sugar")["shopId"] == config.SHOP_ID
          and mongo.list_items()[0]["id"] == "sugar",
          "Mongo adapter stamps inserts, scopes reads, lists, and strips storage IDs")
    check(mongo.update_item("sugar", {"shopId": "caller-shop"})["shopId"] == config.SHOP_ID,
          "Mongo adapter does not allow a patch to transfer shop ownership")
    mongo.update_item("sugar", {"reorderLevel": 5, "targetStock": 10})
    check(mongo.get_item("sugar")["reorderLevel"] == 5
          and mongo.get_item("sugar")["targetStock"] == 10,
          "Mongo adapter persists optional reorder fields")
    cleared = mongo.update_item("sugar", {"reorderLevel": None, "targetStock": None})
    check(cleared["reorderLevel"] is None and cleared["targetStock"] is None,
          "Mongo adapter preserves explicitly cleared reorder fields")
    mongo.db.items.documents["foreign"] = {"_id": "foreign", "id": "foreign", "shopId": "other"}
    try:
        mongo.add_item({"id": "foreign", "nameTe": "do not overwrite"})
        raise AssertionError("a scoped upsert must not replace another shop's _id")
    except RuntimeError as error:
        check(str(error) == "simulated duplicate _id", "Mongo scoped upsert cannot overwrite another shop's id")
    check(mongo.db.items.documents["foreign"]["shopId"] == "other", "the foreign record survives the refused upsert")
    check(mongo.get_invoice("bill-1")["status"] == "void",
          "Mongo adapter patches audit-preserving invoice status")
    once_invoice = mongo.add_invoice({"number": "once"}, "shared-retry-key")
    once_payment = mongo.add_payment({"amountPaise": 100}, "shared-retry-key")
    once_purchase = mongo.add_purchase({"amountPaise": 200}, "shared-retry-key")
    check(mongo.add_invoice({"number": "changed"}, "shared-retry-key") == once_invoice
          and mongo.add_payment({"amountPaise": 999}, "shared-retry-key") == once_payment
          and mongo.add_purchase({"amountPaise": 999}, "shared-retry-key") == once_purchase,
          "Mongo atomic set-on-insert returns original invoice, payment and purchase documents")
    with db.shop_scope("other"):
        other_purchase = mongo.add_purchase({"amountPaise": 300}, "shared-retry-key")
        check(other_purchase["id"] != once_purchase["id"] and other_purchase["amountPaise"] == 300,
              "the same Mongo idempotency key is isolated by account")
    with db.shop_scope("other"):
        check(mongo.get_item("foreign")["shopId"] == "other" and mongo.get_item("sugar") is None,
              "Mongo request scope selects only the current account's tagged records")
    check(mongo.get_item("foreign") is None,
          "leaving the account scope restores the original shop filter")
    from pymongo.errors import DuplicateKeyError
    with patch.object(auth, "init_store", return_value=mongo), patch.object(
        mongo, "save_owner", side_effect=DuplicateKeyError("duplicate email")
    ):
        try:
            auth.create_account("concurrent@example.com", "check-password")
            raise AssertionError("a duplicate-key signup race must be handled")
        except FileExistsError:
            check(True, "Mongo unique-email races become a duplicate-account response, not a 500")
    FakeMongoClient.database = mongo.db
    try:
        reopened = MongoStore("mongodb://fake", "test")
        check(reopened.get_item("sugar")["shopId"] == config.SHOP_ID
              and reopened.db.items.documents["foreign"]["shopId"] == "other",
              "properly tagged records from another shop do not block multi-user startup")
    finally:
        FakeMongoClient.database = None
    check((first, second) == ("BM/26-27/0001", "BM/26-27/0002"),
          "Mongo adapter increments sequential invoice counters")
    mongo.save_owner({"id": "mongo-delete-owner"})
    mongo._insert("shop", {"id": config.SHOP_ID, "name": "Delete me"})
    for collection in ("customers", "payments", "purchases", "adjustments"):
        mongo._insert(collection, {"id": f"mongo-delete-{collection}"})
    mongo.delete_account("mongo-delete-owner")
    check(mongo.get_owner("mongo-delete-owner") is None
          and mongo.db.shop.find_one({"_id": config.SHOP_ID}) is None
          and all(doc.get("shopId") != config.SHOP_ID
                  for collection in db.SHOP_SCOPED
                  for doc in mongo.db[collection].documents.values())
          and not any(re.match(r"^invoice:[^:]+$", key) for key in mongo.db.counters.documents),
          "Mongo account deletion removes only its user, profile, business records and legacy counters")
    check(mongo.db.items.documents["foreign"]["shopId"] == "other",
          "Mongo account deletion preserves another account's records")
    with db.shop_scope("mongo-public-delete"):
        mongo.save_owner({"id": "mongo-public-owner", "shopId": "mongo-public-delete"})
        mongo._insert("shop", {"id": "mongo-public-delete", "name": "Public delete"})
        for collection in db.SHOP_SCOPED:
            mongo._insert(collection, {"id": f"mongo-public-{collection}"})
        mongo.next_invoice_number("2026-11-29T10:00:00+05:30")
        mongo.delete_account("mongo-public-owner")
    check(mongo.get_owner("mongo-public-owner") is None
          and mongo.db.shop.find_one({"_id": "mongo-public-delete"}) is None
          and all(doc.get("shopId") != "mongo-public-delete"
                  for collection in db.SHOP_SCOPED
                  for doc in mongo.db[collection].documents.values())
          and not any(key.startswith("invoice:mongo-public-delete:")
                      for key in mongo.db.counters.documents)
          and mongo.db.items.documents["foreign"]["shopId"] == "other",
          "Mongo public-account deletion removes its counters and records without touching other shops")


# A legacy Mongo database must stop startup, not fall back and seed a new file.
with tempfile.TemporaryDirectory(prefix="bill-master-migration-guard-") as temp_dir:
    legacy = FakeDatabase()
    legacy.items.documents["legacy"] = {"_id": "legacy", "id": "legacy", "nameTe": "పాత వస్తువు"}
    FakeMongoClient.database = legacy
    original = (config.MONGODB_URI, config.STORE_FILE, config.SEED_DEMO_HISTORY, db._store, db.store_warning)
    config.MONGODB_URI = "mongodb://fake"
    config.STORE_FILE = Path(temp_dir) / "must-not-exist.json"
    config.SEED_DEMO_HISTORY = False
    db._store = None
    db.store_warning = None
    try:
        with patch("pymongo.MongoClient", FakeMongoClient):
            try:
                auth.ensure_owner()
                raise AssertionError("legacy MongoDB must stop startup")
            except ShopMigrationRequired:
                check(True, "owner bootstrap propagates the shop migration failure")
            check(db._store is None and not config.STORE_FILE.exists(),
                  "migration failure never falls back or seeds a JSON store")
            check(legacy.items.documents["legacy"] == {"_id": "legacy", "id": "legacy", "nameTe": "పాత వస్తువు"}
                  and not legacy.items.indexes,
                  "the refused boot writes neither seed data, shop ids, nor indexes")
    finally:
        config.MONGODB_URI, config.STORE_FILE, config.SEED_DEMO_HISTORY, db._store, db.store_warning = original
        FakeMongoClient.database = None


with tempfile.TemporaryDirectory(prefix="bill-master-file-store-") as temp_dir:
    file_store = FileStore(Path(temp_dir) / "store.json")
    actual_replace = Path.replace
    retry_count = [0]

    def flaky_replace(source: Path, target: Path) -> Path:
        # Simulate a brief Windows file lock once, then use the real atomic replace.
        if target.name == "store.json" and retry_count[0] == 0:
            retry_count[0] += 1
            raise PermissionError("simulated transient Windows lock")
        return actual_replace(source, target)

    with patch.object(Path, "replace", flaky_replace):
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda i: file_store._insert("checks", {"id": str(i)}), range(24)))
    check(retry_count[0] == 1 and len(file_store._all("checks")) == 24
          and not list(Path(temp_dir).glob("*.tmp")),
          "JSON store retries transient replace locks and keeps concurrent writes intact")

print("All optional-integration checks passed")
