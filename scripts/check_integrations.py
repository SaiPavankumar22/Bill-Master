"""Exercise the optional Nebius and Mongo adapters without external services."""
from __future__ import annotations

import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import config  # noqa: E402
from app.services import nebius, sarvam  # noqa: E402
from app.db import FileStore, MongoStore  # noqa: E402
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
finally:
    config.SARVAM_API_KEY = original_stt_key


class FakeCollection:
    def __init__(self) -> None:
        self.documents: dict[str, dict] = {}
        self.indexes: list[str] = []

    def create_index(self, field: str) -> None:
        self.indexes.append(field)

    def find(self, query: dict, projection: dict) -> list[dict]:
        return [self._project(doc, projection) for doc in self.documents.values()]

    def find_one(self, query: dict, projection: dict | None = None) -> dict | None:
        doc = self.documents.get(query.get("_id"))
        return self._project(doc, projection or {}) if doc else None

    @staticmethod
    def _project(doc: dict, projection: dict) -> dict:
        result = dict(doc)
        if projection.get("_id") == 0:
            result.pop("_id", None)
        return result

    def replace_one(self, query: dict, replacement: dict, upsert: bool = False) -> None:
        self.documents[query["_id"]] = dict(replacement)

    def update_one(self, query: dict, update: dict) -> None:
        doc = self.documents.get(query["_id"])
        if doc:
            doc.update(update.get("$set", {}))
            for key, value in update.get("$inc", {}).items():
                doc[key] = int(doc.get(key, 0)) + value

    def find_one_and_update(self, query: dict, update: dict, upsert: bool, return_document):
        doc = self.documents.setdefault(query["_id"], {"_id": query["_id"]})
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
    def __init__(self, uri: str, **kwargs) -> None:
        self.db = FakeDatabase()
        self.admin = self

    def command(self, name: str) -> dict:
        return {"ok": 1}

    def __getitem__(self, name: str) -> FakeDatabase:
        return self.db


with patch("pymongo.MongoClient", FakeMongoClient):
    mongo = MongoStore("mongodb://fake", "test")
    mongo.add_item({"id": "sugar", "nameTe": "చక్కెర"})
    mongo.add_invoice({"id": "bill-1", "number": "BM/26-27/0001"})
    mongo.set_invoice_status("bill-1", "void")
    first = mongo.next_invoice_number("2026-11-29T10:00:00+05:30")
    second = mongo.next_invoice_number("2026-11-29T10:00:01+05:30")
    check(mongo.kind == "mongo" and mongo.get_item("sugar")["nameTe"] == "చక్కెర"
          and mongo.list_items()[0]["id"] == "sugar",
          "Mongo adapter inserts, reads, lists, and strips storage IDs")
    check(mongo.get_invoice("bill-1")["status"] == "void",
          "Mongo adapter patches audit-preserving invoice status")
    check((first, second) == ("BM/26-27/0001", "BM/26-27/0002"),
          "Mongo adapter increments sequential invoice counters")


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
