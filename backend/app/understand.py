"""Rule-based Telugu bill parser and catalog resolution (the offline fallback)."""
from __future__ import annotations

import re

from .matching import rank_customers, rank_items
from .telugu import clean_text, convert_qty, find_numbers, find_quantity, tokenize

STOP_WORDS = {
    "బిల్లు", "వేయండి", "వేయి", "చేయి", "చేయండి", "ఇవ్వండి", "ఇవ్వు", "కావాలి", "కావాల",
    "బాకీలో", "బాకీ", "బాకీగా", "ఉధార్", "ఉధారులో", "అప్పు", "నగదు", "క్యాష్", "cash", "udhar",
    "కొన్నాను", "కొన్నాం", "కొనుగోలు", "ఇచ్చారు", "ఇచ్చాడు", "ఇచ్చింది", "చెల్లించారు",
    "రూపాయలు", "రూపాయి", "రూ", "rupees", "కి", "కు", "గారికి", "గారు", "గారి", "తో", "లో",
    "ఒక", "ఒకటి",
}

PAYMENT_RE = re.compile(r"(ఇచ్చారు|ఇచ్చాడు|ఇచ్చింది|ఇచ్చేశారు|చెల్లించారు|చెల్లించాడు|కట్టారు|paid|పే చేస|పే చేశారు)")
PURCHASE_RE = re.compile(r"(కొన్నాను|కొన్నాం|కొనుగోలు|సరుకు కొన|కొన్నారు|purchase|స్టాక్ కొన)")
QUERY_RE = re.compile(r"(ఎంత అమ్మకం|అమ్మకం ఎంత|ఈ రోజు ఎంత|ఎంత వచ్చింది|ఎంత బిల్లు|టోటల్|sales|అమ్మకాలు ఎంత)")
UDHAR_RE = re.compile(r"(బాకీ|ఉధార్|ఉధారు|అప్పు|udhar|baaki|baki|ఖాతా)")
CASH_RE = re.compile(r"(నగదు|క్యాష్|cash|నగదుగా|క్యాష్‌లో)")
SEGMENT_SPLIT = re.compile(r"[,;\n।]|\s(?:మరియు|ఇంకా|తర్వాత|and|plus)\s")
BRIEFING_RE = re.compile(r"(ఈ రోజు.*(వివరాలు|లెక్కలు|సారాంశం|బ్రీఫింగ్)|(వివరాలు|లెక్కలు|సారాంశం|బ్రీఫింగ్).*ఈ రోజు|daily briefing|today's briefing|today briefing)", re.IGNORECASE)
STOCK_RE = re.compile(r"(స్టాక్|స్టాకు|నిల్వ|ఇన్వెంటరీ|stock|inventory)", re.IGNORECASE)
SOLD_QUERY_RE = re.compile(r"(ఎంత అమ్మాను|ఎన్ని అమ్మాను|ఎన్ని అమ్మాయి|అమ్ముడయ్యాయి|అమ్మినవి|sold)", re.IGNORECASE)
LOW_STOCK_RE = re.compile(r"(తక్కువ స్టాక్|స్టాక్ తక్కువ|స్టాక్ అయిపోయినవి|స్టాక్ లేనివి|స్టాక్ లేని వస్తువులు|out of stock|out-of-stock|low stock)", re.IGNORECASE)
RECOUNT_ACTION_RE = re.compile(r"(ఉంచు|ఉంచండి|అప్డేట్|మార్చు|మార్చండి|సరిచేయి|లెక్కపెట్టు|లెక్క|recount|update|set)", re.IGNORECASE)
STOCK_QUESTION_RE = re.compile(r"(ఎంత|ఎన్ని|ఏది|ఏవి|చెప్పు|చెప్పండి|చూపించు|how much|how many|what|show)", re.IGNORECASE)
INVENTORY_STOP_WORDS = STOP_WORDS | {
    "స్టాక్", "స్టాకు", "నిల్వ", "ఇన్వెంటరీ", "stock", "inventory", "ఎంత", "ఎన్ని",
    "ఏది", "ఏవి", "ఉంది", "ఉన్నాయి", "ఉంచు", "ఉంచండి", "అప్డేట్", "మార్చు",
    "మార్చండి", "సరిచేయి", "లెక్కపెట్టు", "లెక్క", "చెప్పు", "చెప్పండి", "చూపించు",
    "ప్రస్తుత", "మొత్తం", "అమ్మాను", "అమ్మాయి", "అమ్ముడయ్యాయి", "అమ్మినవి", "అమ్మకాలు",
    "వస్తువు", "వస్తువులు", "వస్తువుల", "how", "much", "many", "what", "show", "current",
    "sold", "recount", "update", "set", "is", "are", "the", "of", "in", "physical", "count",
}


def unknown(note: str) -> dict:
    return {
        "intent": "unknown",
        "customer": None,
        "items": [],
        "payment_mode": None,
        "amount": None,
        "confidence": {"customer": 0.0, "items": 0.0, "payment_mode": 0.0, "qty": 0.0},
        "source": "local",
        "note": note,
    }


def parse_local(transcript: str, items: list[dict], customers: list[dict]) -> dict:
    text = clean_text(transcript)
    if len(text) < 2:
        return unknown("empty")

    tokens = tokenize(text)

    if BRIEFING_RE.search(text):
        return {
            "intent": "daily_briefing", "customer": None, "items": [], "payment_mode": None,
            "amount": None,
            "confidence": {"customer": 0.0, "items": 0.95, "payment_mode": 0.0, "qty": 0.0},
            "source": "local",
        }

    if LOW_STOCK_RE.search(text):
        return {
            "intent": "stock_query", "stockQuery": "out_of_stock", "customer": None, "items": [],
            "payment_mode": None, "amount": None,
            "confidence": {"customer": 0.0, "items": 0.9, "payment_mode": 0.0, "qty": 0.0},
            "source": "local",
        }

    if (STOCK_RE.search(text) or SOLD_QUERY_RE.search(text)) and not PURCHASE_RE.search(text):
        quantity = find_quantity(tokens, allow_zero=True)
        sold_query = bool(SOLD_QUERY_RE.search(text))
        recount = bool(STOCK_RE.search(text)) and not sold_query and (
            bool(RECOUNT_ACTION_RE.search(text))
            or (quantity is not None and not STOCK_QUESTION_RE.search(text))
        )
        if not recount:
            quantity = None
        remaining = [
            token for index, token in enumerate(tokens)
            if quantity is None or index < quantity["start"] or index >= quantity["end"]
        ]
        content = [token for token in remaining if token not in INVENTORY_STOP_WORDS]
        item_name = " ".join(content)
        if not item_name:
            return unknown("no-stock-item")
        return {
            "intent": "stock_recount" if recount else "stock_query",
            "stockQuery": None if recount else ("sold" if sold_query else "current"),
            "customer": None,
            "items": [{
                "name": item_name,
                "qty": quantity["value"] if quantity else None,
                "unit": quantity["unit"] if quantity else None,
                "qtyConfidence": ((0.9 if quantity["worded"] else 1.0) if quantity else 0.0),
            }],
            "payment_mode": None, "amount": None,
            "confidence": {
                "customer": 0.0, "items": 0.9, "payment_mode": 0.0,
                "qty": (0.9 if quantity else 0.0) if recount else 0.0,
            },
            "source": "local",
        }

    if QUERY_RE.search(text) and not PAYMENT_RE.search(text) and not PURCHASE_RE.search(text):
        return {
            "intent": "sales_query",
            "customer": None,
            "items": [],
            "payment_mode": None,
            "amount": None,
            "confidence": {"customer": 0.0, "items": 0.9, "payment_mode": 0.0, "qty": 0.0},
            "source": "local",
        }

    if PURCHASE_RE.search(text):
        numbers = find_numbers(tokens)
        amount = max(numbers) if numbers else None
        return {
            "intent": "purchase",
            "customer": None,
            "items": [],
            "payment_mode": None,
            "amount": amount,
            "confidence": {
                "customer": 0.0,
                "items": 0.9 if amount else 0.2,
                "payment_mode": 0.0,
                "qty": 0.9 if amount else 0.0,
            },
            "source": "local",
        }

    if PAYMENT_RE.search(text):
        numbers = find_numbers(tokens)
        amount = max(numbers) if numbers else None
        ranked = rank_customers(text, customers)
        top_customer, top_score = ranked[0] if ranked else (None, 0.0)
        customer = top_customer["name"] if top_customer and top_score >= 0.55 else None
        return {
            "intent": "payment",
            "customer": customer,
            "items": [],
            "payment_mode": None,
            "amount": amount,
            "confidence": {
                "customer": top_score if customer else 0.0,
                "items": 0.0,
                "payment_mode": 0.9,
                "qty": 0.9 if amount else 0.1,
            },
            "source": "local",
        }

    ranked_customers = rank_customers(text, customers)
    top_customer, top_customer_score = ranked_customers[0] if ranked_customers else (None, 0.0)
    customer = top_customer["name"] if top_customer and top_customer_score >= 0.55 else None

    if UDHAR_RE.search(text):
        mode, mode_confidence = "udhar", 0.95
    elif CASH_RE.search(text):
        mode, mode_confidence = "cash", 0.95
    else:
        mode, mode_confidence = "cash", 0.45

    parsed_items: list[dict] = []
    item_scores: list[float] = []
    qty_scores: list[float] = []

    # Preserve list separators before clean_text() normalizes punctuation away.
    for segment in SEGMENT_SPLIT.split(transcript):
        segment = clean_text(segment)
        if not segment:
            continue
        segment_tokens = tokenize(segment)
        if not segment_tokens:
            continue
        qty = find_quantity(segment_tokens)
        if qty:
            remaining = [
                token for index, token in enumerate(segment_tokens)
                if index < qty["start"] or index >= qty["end"]
            ]
        else:
            remaining = segment_tokens
        content = [token for token in remaining if token not in STOP_WORDS]
        if not content:
            continue
        content_text = " ".join(content)
        ranked = rank_items(content_text, items)
        best_item, best_score = ranked[0] if ranked else (None, 0.0)

        qty_value = qty["value"] if qty else None
        qty_confidence = (0.9 if qty["worded"] else 1.0) if qty else 0.0
        qty_scores.append(qty_confidence)

        if not best_item or best_score < 0.48:
            parsed_items.append({
                "name": content_text,
                "qty": qty_value,
                "unit": qty["unit"] if qty else None,
                "qtyConfidence": qty_confidence,
            })
            item_scores.append(0.2)
            continue

        parsed_items.append(
            {
                "name": best_item["nameTe"],
                "qty": qty_value,
                "unit": (qty["unit"] if qty and qty["unit"] else best_item["unit"]),
                "qtyConfidence": qty_confidence,
            }
        )
        item_scores.append(best_score)

    if not parsed_items:
        return unknown("no-items")

    # Nothing recognisable at all: ask the shopkeeper to repeat instead of guessing.
    if (
        not any(score >= 0.5 for score in item_scores)
        and customer is None
        and mode_confidence < 0.6
        and not any(score >= 0.45 for score in item_scores)
    ):
        return unknown("garbled")

    return {
        "intent": "new_bill",
        "customer": customer,
        "items": parsed_items,
        "payment_mode": mode,
        "amount": None,
        "confidence": {
            "customer": top_customer_score if customer else 0.0,
            "items": min(item_scores),
            "payment_mode": mode_confidence,
            "qty": min(qty_scores) if qty_scores else 0.0,
        },
        "source": "local",
    }


def resolve(understanding: dict, items: list[dict], customers: list[dict], transcript: str) -> dict:
    """Attach catalog ids, candidate lists and unit conversions to a parse."""
    customer_text = understanding.get("customer") or (transcript if understanding["intent"] in {"new_bill", "payment"} else "")
    customer_candidates: list[dict] = []
    if customer_text:
        for customer, score in rank_customers(customer_text, customers)[:3]:
            if score >= 0.45:
                customer_candidates.append(
                    {
                        "id": customer["id"],
                        "name": customer["name"],
                        "phone": customer["phone"],
                        "score": round(score, 3),
                    }
                )

    resolved_items: list[dict] = []
    for line in understanding.get("items", []):
        spoken = (line.get("name") or "").strip()
        qty = line.get("qty")
        spoken_unit = line.get("unit")
        qty_confidence = line.get("qtyConfidence")
        if not isinstance(qty_confidence, (int, float)):
            qty_confidence = understanding["confidence"].get("qty", 0.0) if qty is not None else 0.0
        ranked = rank_items(spoken, items) if spoken else []
        candidates = [
            {
                "itemId": item["id"],
                "nameTe": item["nameTe"],
                "nameEn": item["nameEn"],
                "unit": item["unit"],
                "pricePaise": item["pricePaise"],
                "taxRate": item["taxRate"],
                "stockTracked": bool(item.get("stockTracked")),
                "soldQty": item.get("soldQty"),
                "currentStockQty": item.get("currentStockQty"),
                "score": round(score, 3),
            }
            for item, score in ranked[:3]
            if score >= 0.45
        ]
        best_item, best_score = ranked[0] if ranked else (None, 0.0)
        matched = best_item if best_item and best_score >= 0.5 else None

        if matched:
            target_unit = matched["unit"]
            final_qty = qty
            unit_mismatch = False
            if qty is not None and spoken_unit and spoken_unit != target_unit:
                converted = convert_qty(float(qty), spoken_unit, target_unit)
                if converted is not None:
                    final_qty = converted
                elif understanding["intent"] == "stock_recount":
                    final_qty = None
                    qty_confidence = 0.0
                    unit_mismatch = True
            resolved_items.append(
                {
                    "spoken": spoken,
                    "itemId": matched["id"],
                    "nameTe": matched["nameTe"],
                    "nameEn": matched["nameEn"],
                    "unit": target_unit,
                    "spokenUnit": spoken_unit,
                    "pricePaise": matched["pricePaise"],
                    "taxRate": matched["taxRate"],
                    "qty": final_qty,
                    "score": round(best_score, 3),
                    "qtyConfidence": qty_confidence,
                    "unitMismatch": unit_mismatch,
                    "stockTracked": bool(matched.get("stockTracked")),
                    "soldQty": matched.get("soldQty"),
                    "currentStockQty": matched.get("currentStockQty"),
                    "candidates": candidates,
                }
            )
        else:
            resolved_items.append(
                {
                    "spoken": spoken,
                    "itemId": None,
                    "nameTe": None,
                    "nameEn": None,
                    "unit": spoken_unit or "pc",
                    "spokenUnit": spoken_unit,
                    "pricePaise": None,
                    "taxRate": None,
                    "qty": qty,
                    "score": round(best_score, 3),
                    "qtyConfidence": qty_confidence,
                    "candidates": candidates,
                }
            )

    understanding["resolution"] = {
        "customerCandidates": customer_candidates,
        "items": resolved_items,
    }
    return understanding
