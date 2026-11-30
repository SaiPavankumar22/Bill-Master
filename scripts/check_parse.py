"""Checks the Telugu rule parser against the six demo utterances.

Run: python scripts/check_parse.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# Windows terminals can default to CP1252, which cannot print Telugu labels.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.seed import SEED_CUSTOMERS, SEED_ITEMS  # noqa: E402
from app.understand import parse_local, resolve  # noqa: E402

ITEMS = [{**item, "id": f"i{index}"} for index, item in enumerate(SEED_ITEMS)]
CUSTOMERS = [{**customer, "id": f"c{index}", "createdAt": ""} for index, customer in enumerate(SEED_CUSTOMERS)]

failures: list[str] = []


def check(label: str, transcript: str, predicate) -> None:
    parsed = parse_local(transcript, ITEMS, CUSTOMERS)
    resolved = resolve(parsed, ITEMS, CUSTOMERS, transcript)
    try:
        predicate(resolved)
    except AssertionError as error:
        failures.append(f"{label}: {error}")
        print(f"FAIL  {label} — {error}")
    else:
        print(f"ok    {label}  ->  {resolved['intent']} / {len(resolved['items'])} item(s) / {resolved['payment_mode']}")


def item_at(resolved: dict, index: int) -> dict:
    items = resolved.get("resolution", {}).get("items", [])
    assert index < len(items), f"expected item #{index + 1}, got {len(items)}"
    return items[index]


def test_udhar_bill(resolved: dict) -> None:
    assert resolved["intent"] == "new_bill", f"intent {resolved['intent']}"
    assert resolved["payment_mode"] == "udhar", f"mode {resolved['payment_mode']}"
    assert len(resolved["resolution"]["items"]) == 2, f"items {len(resolved['resolution']['items'])}"
    first, second = item_at(resolved, 0), item_at(resolved, 1)
    assert first["nameTe"] == "చక్కెర" and abs(first["qty"] - 2) < 0.001, f"first {first}"
    assert first["unit"] == "kg", f"first unit {first['unit']}"
    assert second["nameTe"] == "ఆయిల్ ప్యాకెట్" and abs(second["qty"] - 1) < 0.001, f"second {second}"
    names = [candidate["name"] for candidate in resolved["resolution"]["customerCandidates"]]
    assert "రమేష్" in names and "రమేశ్" in names, f"customer candidates {names}"


def test_cash_bill(resolved: dict) -> None:
    assert resolved["intent"] == "new_bill", f"intent {resolved['intent']}"
    assert resolved["payment_mode"] == "cash", f"mode {resolved['payment_mode']}"
    assert len(resolved["resolution"]["items"]) == 2, f"items {len(resolved['resolution']['items'])}"
    dal, tea = item_at(resolved, 0), item_at(resolved, 1)
    assert dal["nameTe"] == "తూర్ పప్పు" and abs(dal["qty"] - 0.5) < 0.001, f"dal {dal}"
    assert dal["unit"] == "kg", f"dal unit {dal['unit']}"
    assert tea["nameTe"] == "టీ ప్యాకెట్" and abs(tea["qty"] - 2) < 0.001, f"tea {tea}"
    candidates = [candidate["name"] for candidate in resolved["resolution"]["customerCandidates"]]
    assert "సూరజ్" in candidates, f"customers {candidates}"


def test_mixed(resolved: dict) -> None:
    assert resolved["intent"] == "new_bill", f"intent {resolved['intent']}"
    assert resolved["payment_mode"] == "udhar", f"mode {resolved['payment_mode']}"
    sugar, rice = item_at(resolved, 0), item_at(resolved, 1)
    assert sugar["nameTe"] == "చక్కెర" and abs(sugar["qty"] - 1.5) < 0.001, f"sugar {sugar}"
    assert rice["nameTe"] == "సోనా మసూరి బియ్యం" and abs(rice["qty"] - 5) < 0.001, f"rice {rice}"


def test_partial_quantity(resolved: dict) -> None:
    assert resolved["intent"] == "new_bill", f"intent {resolved['intent']}"
    sugar, oil = item_at(resolved, 0), item_at(resolved, 1)
    assert sugar["qty"] == 2 and sugar["qtyConfidence"] >= 0.65, f"clear quantity {sugar}"
    assert oil["qty"] is None and oil["qtyConfidence"] < 0.65, f"missing quantity {oil}"


def test_payment(resolved: dict) -> None:
    assert resolved["intent"] == "payment", f"intent {resolved['intent']}"
    assert abs((resolved["amount"] or 0) - 200) < 0.001, f"amount {resolved['amount']}"
    candidates = [candidate["name"] for candidate in resolved["resolution"]["customerCandidates"]]
    assert "రమేష్" in candidates, f"customers {candidates}"


def test_query(resolved: dict) -> None:
    assert resolved["intent"] == "sales_query", f"intent {resolved['intent']}"


def test_daily_briefing(resolved: dict) -> None:
    assert resolved["intent"] == "daily_briefing", f"intent {resolved['intent']}"
    assert resolved["items"] == [], f"items {resolved['items']}"


def test_garbled(resolved: dict) -> None:
    assert resolved["intent"] == "unknown", f"intent {resolved['intent']}"


def test_purchase(resolved: dict) -> None:
    assert resolved["intent"] == "purchase", f"intent {resolved['intent']}"
    assert abs((resolved["amount"] or 0) - 5000) < 0.001, f"amount {resolved['amount']}"


def test_mixed_english(resolved: dict) -> None:
    assert resolved["intent"] == "new_bill", f"intent {resolved['intent']}"
    assert resolved["payment_mode"] == "udhar", f"mode {resolved['payment_mode']}"
    sugar, oil = item_at(resolved, 0), item_at(resolved, 1)
    assert sugar["nameTe"] == "చక్కెర" and sugar["qty"] == 2 and sugar["unit"] == "kg", f"sugar {sugar}"
    assert oil["nameTe"] == "ఆయిల్ ప్యాకెట్" and oil["qty"] == 1, f"oil {oil}"
    names = [candidate["name"] for candidate in resolved["resolution"]["customerCandidates"]]
    assert "రమేష్" in names and "రమేశ్" in names, f"customer candidates {names}"


def test_hinglish_baaki(resolved: dict) -> None:
    assert resolved["intent"] == "new_bill" and resolved["payment_mode"] == "udhar", f"parse {resolved}"
    dal = item_at(resolved, 0)
    assert dal["nameTe"] == "తూర్ పప్పు" and abs((dal["qty"] or 0) - 0.5) < 0.001, f"dal {dal}"
    assert dal["unit"] == "kg", f"converted unit {dal['unit']}"


def test_stock_query(resolved: dict) -> None:
    assert resolved["intent"] == "stock_query" and resolved["stockQuery"] == "current", f"parse {resolved}"
    assert item_at(resolved, 0)["nameTe"] == "చక్కెర", f"resolution {resolved}"


def test_sold_query(resolved: dict) -> None:
    assert resolved["intent"] == "stock_query" and resolved["stockQuery"] == "sold", f"parse {resolved}"


def test_out_of_stock_query(resolved: dict) -> None:
    assert resolved["intent"] == "stock_query" and resolved["stockQuery"] == "out_of_stock", f"parse {resolved}"
    assert resolved["items"] == [], f"items {resolved['items']}"


def test_stock_recount(resolved: dict) -> None:
    assert resolved["intent"] == "stock_recount", f"parse {resolved}"
    line = item_at(resolved, 0)
    assert line["nameTe"] == "చక్కెర" and line["qty"] == 20 and line["unit"] == "kg", f"line {line}"


def test_zero_stock_recount(resolved: dict) -> None:
    assert resolved["intent"] == "stock_recount", f"parse {resolved}"
    line = item_at(resolved, 0)
    assert line["qty"] == 0 and line["nameTe"] == "చక్కెర", f"line {line}"


def test_recount_unit_mismatch(resolved: dict) -> None:
    assert resolved["intent"] == "stock_recount", f"parse {resolved}"
    line = item_at(resolved, 0)
    assert line["unitMismatch"] and line["qty"] is None and line["qtyConfidence"] == 0, f"line {line}"


CASES = [
    ("బాకీ బిల్లు", "రమేష్ గారికి రెండు కిలోల చక్కెర, ఒక ఆయిల్ ప్యాకెట్ బాకీలో వేయండి", test_udhar_bill),
    ("నగదు బిల్లు", "సూరజ్‌కి 500 గ్రాముల పప్పు, రెండు టీ ప్యాకెట్లు నగదు బిల్లు చేయి", test_cash_bill),
    ("మిక్స్‌డ్ యాస", "షుగర్ ఒకటిన్నర కిలో, రైస్ ఐదు కిలోలు ఉధార్", test_mixed),
    ("ఒక పరిమాణం స్పష్టం, మరొకటి లేదు", "రమేష్ గారికి రెండు కిలోల చక్కెర, ఆయిల్ ప్యాకెట్ బాకీలో వేయండి", test_partial_quantity),
    ("చెల్లింపు", "రమేష్ గారు 200 ఇచ్చారు", test_payment),
    ("రోజు ప్రశ్న", "ఈ రోజు ఎంత అమ్మకం?", test_query),
    ("daily briefing voice intent", "ఈ రోజు లెక్కలు చెప్పు", test_daily_briefing),
    ("English daily briefing voice intent", "daily briefing", test_daily_briefing),
    ("గొల్లపెట్టిన మాట", "రెండు యాక్స్ ప్యాకెట్ అండ్ సం ఏదో", test_garbled),
    ("కొనుగోలు", "ఈ రోజు 5000 సరుకు కొన్నాను", test_purchase),
    ("తెలుగు + English inventory words", "రమేష్ గారికి 2 kg sugar, one oil packet udhar", test_mixed_english),
    ("Hindi/Urdu baaki + gram conversion", "రమేష్ కి ఐదు వందల గ్రాముల పప్పు baaki", test_hinglish_baaki),
    ("current stock query", "చక్కెర స్టాక్ ఎంత ఉంది?", test_stock_query),
    ("all-time sold query", "చక్కెర ఎన్ని అమ్మాయి?", test_sold_query),
    ("out-of-stock query", "స్టాక్ అయిపోయినవి ఏవి?", test_out_of_stock_query),
    ("confirmed physical stock recount", "చక్కెర స్టాక్ ఇరవై కిలోలు ఉంచు", test_stock_recount),
    ("zero physical stock recount", "చక్కెర స్టాక్ సున్నా", test_zero_stock_recount),
    ("physical stock statement", "చక్కెర స్టాక్ 20 కిలోలు ఉంది", test_stock_recount),
    ("recount rejects incompatible units", "చక్కెర స్టాక్ 2 ప్యాకెట్లు ఉంచు", test_recount_unit_mismatch),
    ("stock purchase stays a purchase", "స్టాక్ 5000 కొన్నాను", test_purchase),
]

for case_label, utterance, predicate in CASES:
    check(case_label, utterance, predicate)

if failures:
    print(f"\n{len(failures)} parse check(s) failed")
    sys.exit(1)
print(f"\nAll {len(CASES)} parse checks passed")
