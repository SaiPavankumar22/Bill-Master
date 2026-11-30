"""Nebius AI Studio (OpenAI-compatible) transcript understanding."""
from __future__ import annotations

import json
import logging
import re

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .. import config
from ..models import UNITS

log = logging.getLogger("billmaster.nebius")
INTENTS = {"new_bill", "payment", "purchase", "sales_query", "daily_briefing", "stock_query", "stock_recount", "unknown"}

UNDERSTANDING_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["intent", "customer", "items", "payment_mode", "amount", "confidence"],
    "properties": {
        "intent": {"type": "string", "enum": sorted(INTENTS)},
        "customer": {"type": ["string", "null"]},
        "items": {
            "type": "array",
            "maxItems": 25,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "qty", "unit"],
                "properties": {
                    "name": {"type": "string"},
                    "qty": {"type": ["number", "null"]},
                    "unit": {"type": ["string", "null"], "enum": [*sorted(UNITS), None]},
                },
            },
        },
        "payment_mode": {"type": ["string", "null"], "enum": ["cash", "udhar", None]},
        "amount": {"type": ["number", "null"]},
        "stockQuery": {"type": ["string", "null"], "enum": ["current", "sold", "out_of_stock", None]},
        "confidence": {
            "type": "object",
            "additionalProperties": False,
            "required": ["customer", "items", "payment_mode", "qty"],
            "properties": {
                "customer": {"type": "number", "minimum": 0, "maximum": 1},
                "items": {"type": "number", "minimum": 0, "maximum": 1},
                "payment_mode": {"type": "number", "minimum": 0, "maximum": 1},
                "qty": {"type": "number", "minimum": 0, "maximum": 1},
            },
        },
    },
}


class AIItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str = ""
    qty: float | None = None
    unit: str | None = None


class AIConfidence(BaseModel):
    model_config = ConfigDict(extra="ignore")
    customer: float = 0.0
    items: float = 0.0
    payment_mode: float = 0.0
    qty: float = 0.0


class AIResult(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)
    intent: str = "unknown"
    customer: str | None = None
    items: list[AIItem] = Field(default_factory=list)
    payment_mode: str | None = None
    amount: float | None = None
    stock_query: str | None = Field(default=None, alias="stockQuery")
    confidence: AIConfidence = Field(default_factory=AIConfidence)


SYSTEM_PROMPT = """You are a billing assistant for a Telugu-speaking kirana (grocery) shop in Andhra Pradesh / Telangana.
Convert one spoken utterance into JSON for the shop app.

The shopkeeper speaks Telugu mixed with English grocery words and Hindi/Urdu words.

NUMBER WORDS: ఒకటి/ఒక=1, రెండు=2, మూడు=3, నాలుగు=4, ఐదు=5, ఆరు=6, ఏడు=7, ఎనిమిది=8, తొమ్మిది=9, పది=10,
పదిహేను=15, ఇరవై=20, ముప్పై=30, యాభై=50, వంద=100, ఐదు వందలు=500, వెయ్యి=1000,
ఒకటిన్నర=1.5, రెండున్నర=2.5, అర=0.5, పావు=0.25.

UNITS: కిలో/కిలోలు=kg, గ్రాము/గ్రాములు=g, లీటర్=litre, మిల్లీ=ml, ప్యాకెట్/ప్యాకెట్లు=packet, పీస్=pc, డజను=dozen, బస్తా=bag.
Convert "500 గ్రాములు" to qty 0.5 with unit kg. "రెండు టీ ప్యాకెట్లు" is qty 2, unit packet.

RULES:
- Item "name" must be the item as spoken (Telugu or English). Never invent an item that was not said.
- Never output prices; the app looks prices up from its catalog.
- బాకీ / ఉధార్ / అప్పు / udhar / baaki => payment_mode "udhar". నగదు / క్యాష్ / cash => "cash".
  If the utterance does not say which, return null for payment_mode and confidence below 0.6.
- "రమేష్ గారు 200 ఇచ్చారు" => intent "payment", customer "రమేష్", amount 200.
- "ఈ రోజు 5000 సరుకు కొన్నాను" => intent "purchase", amount 5000.
- "ఈ రోజు ఎంత అమ్మకం?" => intent "sales_query".
- "ఈ రోజు లెక్కలు చెప్పు" or "daily briefing" => intent "daily_briefing", items [].
- "చక్కెర స్టాక్ ఎంత ఉంది?" => intent "stock_query", stockQuery "current", one named item with qty null.
- "చక్కెర ఎన్ని అమ్మాయి?" => intent "stock_query", stockQuery "sold", one named item with qty null.
- "స్టాక్ అయిపోయినవి ఏవి?" => intent "stock_query", stockQuery "out_of_stock", items [].
- "చక్కెర స్టాక్ ఇరవై ఉంచు" or "చక్కెర స్టాక్ 0" => intent "stock_recount", one named item with the physical qty and unit. Zero is valid only for stock_recount.
- Garbled, unrelated or no clear items => intent "unknown" with low confidence.
- confidence is per field, 0 to 1, honest about uncertainty. Similar names such as రమేష్ and రమేశ్ must not be resolved by you: return the spoken name.

Examples:
"రమేష్ గారికి రెండు కిలోల చక్కెర, ఒక ఆయిల్ ప్యాకెట్ బాకీలో వేయండి"
=> {"intent":"new_bill","customer":"రమేష్","items":[{"name":"చక్కెర","qty":2,"unit":"kg"},{"name":"ఆయిల్ ప్యాకెట్","qty":1,"unit":"packet"}],"payment_mode":"udhar","amount":null,"confidence":{"customer":0.9,"items":0.92,"payment_mode":0.95,"qty":0.95}}

"సూరజ్‌కి 500 గ్రాముల పప్పు, రెండు టీ ప్యాకెట్లు నగదు బిల్లు చేయి"
=> {"intent":"new_bill","customer":"సూరజ్","items":[{"name":"పప్పు","qty":0.5,"unit":"kg"},{"name":"టీ ప్యాకెట్","qty":2,"unit":"packet"}],"payment_mode":"cash","amount":null,"confidence":{"customer":0.9,"items":0.9,"payment_mode":0.93,"qty":0.9}}

Return JSON only, matching the given schema. No prose, no markdown fences."""


def _catalog_context(items: list[dict], customers: list[dict]) -> str:
    item_lines = []
    for item in items:
        aliases = ", ".join(item.get("aliases", [])[:4])
        item_lines.append(f"- {item['nameTe']} ({item.get('nameEn', '')}; {aliases}) — unit {item['unit']}")
    # Names help resolve voice mentions; phone numbers add no parsing value and
    # should not be sent to the external model.
    customer_lines = [f"- {customer['name']}" for customer in customers]
    return "SHOP CATALOG:\n" + "\n".join(item_lines) + "\n\nCUSTOMERS:\n" + "\n".join(customer_lines)


def _extract_json(content: str) -> dict | None:
    text = content.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return parsed if isinstance(parsed, dict) else None


def _normalise(result: AIResult) -> dict:
    intent = result.intent if result.intent in INTENTS else "unknown"
    mode = result.payment_mode if result.payment_mode in {"cash", "udhar"} else None
    items = []
    for item in result.items:
        name = (item.name or "").strip()
        if not name:
            continue
        valid_qty = item.qty is not None and (
            item.qty > 0 or (intent == "stock_recount" and item.qty >= 0)
        )
        qty = item.qty if valid_qty else None
        unit = item.unit if item.unit in UNITS else None
        items.append({"name": name, "qty": qty, "unit": unit})
    amount = result.amount if result.amount is not None and result.amount > 0 else None
    return {
        "intent": intent,
        "customer": (result.customer or "").strip() or None,
        "items": items,
        "payment_mode": mode,
        "amount": amount,
        "stockQuery": result.stock_query if intent == "stock_query" and result.stock_query in {"current", "sold", "out_of_stock"} else None,
        "confidence": {
            "customer": min(1.0, max(0.0, result.confidence.customer)),
            "items": min(1.0, max(0.0, result.confidence.items)),
            "payment_mode": min(1.0, max(0.0, result.confidence.payment_mode)),
            "qty": min(1.0, max(0.0, result.confidence.qty)),
        },
        "source": "nebius",
    }


def _request(client: httpx.Client, transcript: str, system: str, strict: bool) -> str | None:
    model = config.NEBIUS_MODEL if config.NEBIUS_MODEL in config.ALLOWED_MODELS else "google/gemma-3-27b-it"
    body = {
        "model": model,
        "temperature": 0.1,
        "max_tokens": 800,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": transcript},
        ],
        "response_format": (
            {
                "type": "json_schema",
                "json_schema": {"name": "bill_understanding", "strict": True, "schema": UNDERSTANDING_SCHEMA},
            }
            if strict
            else {"type": "json_object"}
        ),
    }
    response = client.post(
        f"{config.NEBIUS_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {config.NEBIUS_API_KEY}", "Content-Type": "application/json"},
        json=body,
    )
    if response.status_code >= 400:
        return None
    data = response.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None


def ai_understand(transcript: str, items: list[dict], customers: list[dict]) -> dict | None:
    """Call Nebius; return None on any failure so the caller falls back to the rule parser."""
    if not config.NEBIUS_API_KEY:
        return None

    system = SYSTEM_PROMPT + "\n\n" + _catalog_context(items, customers)
    try:
        with httpx.Client(timeout=httpx.Timeout(20.0, connect=8.0)) as client:
            content = _request(client, transcript, system, strict=True)
            if content is None:
                content = _request(client, transcript, system, strict=False)
            if content is None:
                return None
            parsed = _extract_json(content)
            if parsed is None:
                return None
            try:
                return _normalise(AIResult.model_validate(parsed))
            except ValidationError:
                # One repair attempt: hand the model its own output plus the error.
                repair = (
                    transcript
                    + "\n\nYour previous JSON was invalid for the schema. Return corrected JSON only.\n"
                    + content[:2000]
                )
                content = _request(client, repair, system, strict=True)
                parsed = _extract_json(content) if content else None
                if parsed is None:
                    return None
                try:
                    return _normalise(AIResult.model_validate(parsed))
                except ValidationError:
                    return None
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Nebius request failed: %s", exc.__class__.__name__)
        return None
