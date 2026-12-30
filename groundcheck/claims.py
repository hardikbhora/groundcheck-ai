"""Claim and sentence handling for the GroundCheck core."""

from __future__ import annotations

import re

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")
_SAFE_COMPOUND = re.compile(r";\s*|\s+\b(?:but|whereas)\b\s+", re.IGNORECASE)


def split_sentences(text: str) -> list[str]:
    """Split text on sentence boundaries while retaining each sentence verbatim."""
    return [part.strip() for part in _SENTENCE_END.split(text.strip()) if part.strip()]


def extract_claims(answer: str) -> list[str]:
    """Extract sentence-sized claims; split only explicit contrastive clauses."""
    claims: list[str] = []
    for sentence in split_sentences(answer):
        pieces = _SAFE_COMPOUND.split(sentence)
        claims.extend(piece.strip(" ,") for piece in pieces if piece.strip(" ,"))
    return claims
