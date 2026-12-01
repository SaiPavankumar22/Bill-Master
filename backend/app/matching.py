"""Fuzzy matching of spoken item and customer names against the catalog."""
from __future__ import annotations

from .telugu import (
    fold_telugu,
    latin_skeleton,
    normalized_tokens,
    strip_honorific,
    synonym_variants,
)


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, start=1):
        current = [i]
        for j, char_b in enumerate(b, start=1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (0 if char_a == char_b else 1),
                )
            )
        previous = current
    return previous[-1]


def similarity(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return max(0.0, 1 - levenshtein(a, b) / max(len(a), len(b)))


def _score_latin(text_latin: str, alias_latin: str) -> float:
    """Compare phonetic spellings so షుగర్, shugar and sugar all agree."""
    if len(alias_latin) < 3 or len(text_latin) < 3:
        return 0.0
    if text_latin == alias_latin:
        return 1.0
    padded_text = f" {text_latin} "
    if f" {alias_latin} " in padded_text:
        return 0.92
    text_tokens = text_latin.split(" ")
    alias_tokens = alias_latin.split(" ")
    matched = 0.0
    for alias_token in alias_tokens:
        token_best = max((similarity(token, alias_token) for token in text_tokens), default=0.0)
        if token_best >= 0.78:
            matched += token_best
    return (matched / len(alias_tokens)) * 0.9


def _score_alias(text_folded: str, text_latin: str, text_tokens: list[str], alias: str) -> float:
    folded_alias = fold_telugu(alias)
    if len(folded_alias) < 2:
        return 0.0
    best = 0.0
    if text_folded == folded_alias:
        return 1.0
    if folded_alias in text_folded:
        best = max(best, 0.9 + min(0.08, len(folded_alias) / 200))
    if text_folded in folded_alias and len(text_folded) >= 3:
        best = max(best, 0.74)

    alias_tokens = [strip_honorific(token) for token in folded_alias.split(" ") if token]
    matched = 0.0
    for alias_token in alias_tokens:
        token_best = 0.0
        for token in text_tokens:
            token_best = max(token_best, similarity(token, alias_token))
        if token_best >= 0.8:
            matched += token_best
    if alias_tokens:
        best = max(best, (matched / len(alias_tokens)) * 0.86)
    best = max(best, _score_latin(text_latin, latin_skeleton(alias)))
    return min(1.0, best)


def item_aliases(item: dict) -> list[str]:
    """Every name the shop uses for this item, in both scripts and as synonyms."""
    base = [item.get("nameTe", ""), item.get("nameEn", ""), *item.get("aliases", [])]
    expanded: list[str] = []
    for alias in base:
        if alias:
            expanded.append(alias)
            expanded.extend(synonym_variants(alias))
    return [alias for alias in dict.fromkeys(expanded) if alias]


def score_item(text: str, item: dict) -> float:
    folded = fold_telugu(text)
    if not folded:
        return 0.0
    tokens = normalized_tokens(text)
    latin = latin_skeleton(folded)
    return max(
        (_score_alias(folded, latin, tokens, alias) for alias in item_aliases(item)),
        default=0.0,
    )


def score_customer(text: str, customer: dict) -> float:
    folded = fold_telugu(text)
    if not folded:
        return 0.0
    tokens = normalized_tokens(text)
    best = _score_alias(folded, latin_skeleton(folded), tokens, customer.get("name", ""))
    digits = "".join(ch for ch in text if ch.isdigit())
    phone = "".join(ch for ch in customer.get("phone", "") if ch.isdigit())
    if len(phone) >= 8 and phone[-8:] in digits:
        best = max(best, 0.99)
    return best


def rank_items(text: str, items: list[dict]) -> list[tuple[dict, float]]:
    return sorted(((item, score_item(text, item)) for item in items), key=lambda pair: pair[1], reverse=True)


def rank_customers(text: str, customers: list[dict]) -> list[tuple[dict, float]]:
    return sorted(((customer, score_customer(text, customer)) for customer in customers), key=lambda pair: pair[1], reverse=True)