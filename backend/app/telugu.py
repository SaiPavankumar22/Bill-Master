"""Telugu number words, units and quantity conversion used by the rule parser."""
from __future__ import annotations

import re

TE_DIGIT_TABLE = str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")

_PUNCT = re.compile(r"[.,!?;:\"'“”‘’()\[\]{}<>/\\|@#$%^&*_+=~`।]")


def normalize_digits(text: str) -> str:
    return text.translate(TE_DIGIT_TABLE)


def clean_text(text: str) -> str:
    text = normalize_digits(text).replace("\u200c", "").replace("\u200d", "")
    text = text.lower()
    text = _PUNCT.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> list[str]:
    cleaned = clean_text(text)
    return cleaned.split(" ") if cleaned else []


UNIT_WORDS: dict[str, str] = {
    "కిలో": "kg", "కిలోలు": "kg", "కిలోల": "kg", "కిలోలకి": "kg", "కేజీ": "kg", "కేజీలు": "kg",
    "కిలోగ్రాము": "kg", "కిలోగ్రాములు": "kg", "కిలోగ్రామ్": "kg",
    "kg": "kg", "kgs": "kg", "kilo": "kg", "kilos": "kg",
    "గ్రాము": "g", "గ్రాములు": "g", "గ్రాముల": "g", "గ్రామ్": "g", "గ్రా": "g",
    "gm": "g", "gms": "g", "g": "g", "gram": "g", "grams": "g",
    "లీటర్": "litre", "లీటర్లు": "litre", "లీటర్ల": "litre", "లీటరు": "litre", "లిటర్": "litre",
    "ltr": "litre", "litre": "litre", "liter": "litre", "litres": "litre", "liters": "litre",
    "మిల్లీలీటర్": "ml", "మిల్లీ": "ml", "ml": "ml",
    "ప్యాకెట్": "packet", "ప్యాకెట్లు": "packet", "ప్యాకెట్ల": "packet", "పాకెట్": "packet",
    "ప్యాక్": "packet", "packet": "packet", "packets": "packet", "pack": "packet",
    "పీస్": "pc", "పీసులు": "pc", "పీస్లు": "pc", "నగ": "pc",
    "pc": "pc", "pcs": "pc", "piece": "pc", "pieces": "pc",
    "డజను": "dozen", "డజన్": "dozen", "dozen": "dozen",
    "బస్తా": "bag", "బస్తాలు": "bag", "బస్తాల": "bag", "bag": "bag", "bags": "bag",
}

NUMBER_WORDS: dict[str, float] = {
    "సున్నా": 0, "ఒకటి": 1, "ఒక": 1, "ఒక్క": 1, "ఒకే": 1,
    "రెండు": 2, "రెండ": 2, "డబుల్": 2,
    "మూడు": 3, "మూడ": 3,
    "నాలుగు": 4, "నాలుగ": 4, "నాల్గు": 4, "నాల్గ": 4,
    "ఐదు": 5, "ఐద": 5,
    "ఆరు": 6, "ఆర": 6,
    "ఏడు": 7, "ఏడ": 7,
    "ఎనిమిది": 8, "ఎనిమిద": 8,
    "తొమ్మిది": 9, "తొమ్మిద": 9,
    "పది": 10, "పద": 10,
    "పదకొండు": 11, "పదకొండ": 11,
    "పన్నెండు": 12, "పన్నెండ": 12,
    "పదమూడు": 13, "పదమూడ": 13,
    "పద్నాలుగు": 14, "పద్నాలుగ": 14, "పద్నాల్గు": 14,
    "పదిహేను": 15, "పదిహేన": 15,
    "పదహారు": 16, "పదహార": 16,
    "పదిహేడు": 17, "పదిహేడ": 17,
    "పద్దెనిమిది": 18, "పద్దెనిమిద": 18,
    "పంతొమ్మిది": 19, "పంతొమ్మిద": 19,
    "ఇరవై": 20, "ఇరవయ్య": 20,
    "ముప్పై": 30, "ముప్పయ్": 30,
    "నలభై": 40, "నలభయ్": 40,
    "యాభై": 50, "యాభయ్": 50,
    "అరవై": 60, "అరవయ్": 60,
    "డెబ్బై": 70, "డెబ్బయ్": 70,
    "ఎనభై": 80, "ఎనభయ్": 80,
    "తొంభై": 90, "తొంభయ్": 90,
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

HUNDRED_WORDS = {"వంద", "వందలు", "వందల", "నూరు", "వందకి", "hundred", "hundreds"}
THOUSAND_WORDS = {"వెయ్యి", "వేయి", "వేలు", "వేల", "వేయికి", "thousand", "thousands"}

UNIT_FAMILY: dict[str, tuple[str, float]] = {
    "kg": ("mass", 1000), "g": ("mass", 1),
    "litre": ("volume", 1000), "ml": ("volume", 1),
    "pc": ("count", 1), "packet": ("count", 1), "dozen": ("count", 12), "bag": ("count", 1),
}


def detect_unit(token: str) -> str | None:
    return UNIT_WORDS.get(token)


def convert_qty(qty: float, source: str, target: str) -> float | None:
    if source not in UNIT_FAMILY or target not in UNIT_FAMILY:
        return None
    source_family, source_factor = UNIT_FAMILY[source]
    target_family, target_factor = UNIT_FAMILY[target]
    if source_family != target_family:
        return None
    return round(qty * source_factor / target_factor, 3)


def same_family(source: str, target: str) -> bool:
    return source in UNIT_FAMILY and target in UNIT_FAMILY and UNIT_FAMILY[source][0] == UNIT_FAMILY[target][0]


def _number_from_words(tokens: list[str], start: int) -> tuple[float, int, bool] | None:
    if start >= len(tokens):
        return None
    first = tokens[start]

    if first.endswith("న్నర"):
        base = NUMBER_WORDS.get(first[:-4])
        if base is not None:
            return base + 0.5, start + 1, True
    if first in {"అర", "అరకిలో", "అరకు"}:
        return 0.5, start + 1, True
    if first in {"పావు", "పావుకిలో"}:
        return 0.25, start + 1, True

    if re.fullmatch(r"\d+(\.\d+)?", first):
        return float(first), start + 1, False
    if re.fullmatch(r"\d+/\d+", first):
        numerator, denominator = first.split("/")
        if float(denominator):
            return float(numerator) / float(denominator), start + 1, False

    total = 0.0
    current = 0.0
    used = False
    i = start
    while i < len(tokens) and i < start + 4:
        token = tokens[i]
        base = NUMBER_WORDS.get(token)
        if base is not None:
            current += base
            used = True
            i += 1
            continue
        if token.endswith("న్నర"):
            inner = NUMBER_WORDS.get(token[:-4])
            if inner is not None:
                current += inner + 0.5
                used = True
                i += 1
            break
        if token in HUNDRED_WORDS:
            current = (current or 1) * 100
            used = True
            i += 1
            continue
        if token in THOUSAND_WORDS:
            total += (current or 1) * 1000
            current = 0
            used = True
            i += 1
            continue
        break
    if not used:
        return None
    return total + current, i, True


def find_quantity(tokens: list[str], *, allow_zero: bool = False) -> dict | None:
    for index, _token in enumerate(tokens):
        parsed = _number_from_words(tokens, index)
        if not parsed:
            continue
        value, end, worded = parsed
        if value < 0 or (value == 0 and not allow_zero):
            continue
        unit = None
        if end < len(tokens):
            maybe_unit = detect_unit(tokens[end])
            if maybe_unit:
                unit = maybe_unit
                end += 1
        return {"value": value, "start": index, "end": end, "unit": unit, "worded": worded}
    return None


def find_numbers(tokens: list[str]) -> list[float]:
    found: list[float] = []
    index = 0
    while index < len(tokens):
        parsed = _number_from_words(tokens, index)
        if parsed and parsed[0] > 0:
            found.append(parsed[0])
            index = parsed[1]
        else:
            index += 1
    return found


def fold_telugu(text: str) -> str:
    text = clean_text(text)
    for source, target in (("ష", "స"), ("శ", "స"), ("ణ", "న"), ("ఱ", "ర"), ("ళ", "ల")):
        text = text.replace(source, target)
    text = text.replace("ఁ", "").replace("ం", "").replace("ః", "")
    return re.sub(r"\s+", " ", text).strip()


HONORIFICS = ("గారికి", "గారు", "గారి", "గారూ", "అండి", "కి", "కు", "కై", "ని", "ను", "లో", "తో", "కోసం")


def strip_honorific(token: str) -> str:
    for suffix in HONORIFICS:
        if len(token) > len(suffix) + 2 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def normalized_tokens(text: str) -> list[str]:
    return [strip_honorific(token) for token in fold_telugu(text).split(" ") if token]
