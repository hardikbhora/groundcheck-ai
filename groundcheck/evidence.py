"""Lexical evidence retrieval. Similarity is for ranking, never proof."""

from __future__ import annotations

import re
from collections import Counter

from .claims import split_sentences

_WORD = re.compile(r"[a-z]+(?:['-][a-z]+)?|\d+(?:\.\d+)?")
_STOP = frozenset("a an the is are was were be been being to of in on at by for from with as this that these those it its their they them he she we you will shall do does did has have had".split())
_ALIASES = {"employees": "staff", "employee": "staff", "workers": "staff", "worker": "staff", "request": "ask", "requested": "ask", "requests": "ask", "requesting": "ask", "may": "may", "can": "may", "could": "may", "must": "must", "required": "must", "require": "must", "requires": "must", "days": "day", "weeks": "week", "months": "month", "per": "each", "many": "up"}
CRITICAL = frozenset("not never only must may except unless without required prohibited forbidden can cannot before after within atleast atmost more less upto no any all".split())
_NUMBER_WORDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "fourteen": "14", "thirty": "30"}


def tokens(text: str, *, keep_stop: bool = False) -> list[str]:
    """Normalize words without dropping policy-bearing terms or quantities."""
    normalized: list[str] = []
    for token in _WORD.findall(text.lower()):
        token = _NUMBER_WORDS.get(token, token)
        token = _ALIASES.get(token, token)
        if keep_stop or token not in _STOP:
            normalized.append(token)
    return normalized


def retrieve_evidence(reference: str, claim: str, limit: int = 5) -> list[tuple[str, float]]:
    """Return several candidate sentences ranked by weighted token overlap."""
    claim_tokens = Counter(tokens(claim))
    if not claim_tokens:
        return []
    candidates: list[tuple[str, float]] = []
    for sentence in split_sentences(reference):
        evidence_tokens = Counter(tokens(sentence))
        if not evidence_tokens:
            continue
        overlap = sum(min(count, evidence_tokens[token]) for token, count in claim_tokens.items())
        score = overlap / max(1, len(claim_tokens))
        if score:
            candidates.append((sentence, score))
    return sorted(candidates, key=lambda item: item[1], reverse=True)[:limit]
