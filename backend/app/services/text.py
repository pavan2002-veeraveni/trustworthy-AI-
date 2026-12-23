"""Small deterministic text helpers shared by retrieval, claims and judging."""
import re

_STOP = set("a an and are as at be by can for from has have in is it its of on or per so that the their "
            "this to was we will with you your now new each".split())


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def tokens(text: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace(",", "")))


def negated(text: str) -> bool:
    return bool(re.search(r"\b(no|not|never|cannot|can't|without|disabled|removed)\b", text, re.I))
