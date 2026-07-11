from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping

STOPWORDS = {
    "a",
    "about",
    "after",
    "again",
    "against",
    "all",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "between",
    "but",
    "by",
    "can",
    "during",
    "for",
    "from",
    "he",
    "her",
    "his",
    "in",
    "into",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "she",
    "that",
    "the",
    "their",
    "them",
    "they",
    "this",
    "to",
    "under",
    "when",
    "while",
    "who",
    "with",
    "world",
    "young",
}


def normalize_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", ascii_text.lower()).strip()


def split_people(value: str | None) -> tuple[str, ...]:
    if not value or value == "N/A":
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip() and part.strip() != "N/A")


def split_genres(value: str | None) -> tuple[str, ...]:
    return split_people(value)


def parse_int(value: str | None) -> int | None:
    if not value or value == "N/A":
        return None
    match = re.search(r"\d{4}", value)
    if match:
        return int(match.group(0))
    digits = re.sub(r"[^\d]", "", value)
    return int(digits) if digits else None


def parse_float(value: str | None) -> float | None:
    if not value or value == "N/A":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def parse_votes(value: str | None) -> int | None:
    if not value or value == "N/A":
        return None
    digits = re.sub(r"[^\d]", "", value)
    return int(digits) if digits else None


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z][a-zA-Z'-]{2,}", text.lower())
    return [token.strip("'-") for token in tokens if token.strip("'-") not in STOPWORDS]


def term_vector(text: str) -> Counter[str]:
    return Counter(tokenize(text))


def weighted_cosine(left: Mapping[str, float], right: Mapping[str, float]) -> float:
    if not left or not right:
        return 0.0

    dot = sum(weight * right.get(key, 0.0) for key, weight in left.items())
    left_norm = math.sqrt(sum(weight * weight for weight in left.values()))
    right_norm = math.sqrt(sum(weight * weight for weight in right.values()))

    if left_norm == 0 or right_norm == 0:
        return 0.0

    return dot / (left_norm * right_norm)


def top_items(weights: Mapping[str, float], limit: int = 8) -> list[tuple[str, float]]:
    if not weights:
        return []

    max_weight = max(weights.values()) or 1.0
    items = ((name, round(weight / max_weight, 3)) for name, weight in weights.items())
    return sorted(items, key=lambda item: (-item[1], item[0]))[:limit]


def add_weight(weights: dict[str, float], values: Iterable[str], amount: float) -> None:
    for value in values:
        key = value.strip()
        if key:
            weights[key] = weights.get(key, 0.0) + amount
