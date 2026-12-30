"""Conservative claim-level groundedness checks using transparent rules."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .claims import extract_claims
from .evidence import CRITICAL, retrieve_evidence, tokens


@dataclass(frozen=True)
class ClaimResult:
    claim: str
    verdict: str
    evidence: str | None
    reason: str


@dataclass(frozen=True)
class GroundednessResult:
    claims: list[ClaimResult]
    groundedness_score: float

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation."""
        return {"claims": [asdict(item) for item in self.claims], "groundedness_score": self.groundedness_score}


_UNIT = re.compile(r"\b(?:day|week|month|year|hour|minute|percent)s?\b|%", re.I)
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|fourteen|thirty)\b", re.I)


def _fact_tokens(text: str) -> set[str]:
    return set(tokens(text))


def _number_unit(text: str) -> set[tuple[str, str]]:
    number_words = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10", "fourteen": "14", "thirty": "30"}
    nums = [number_words.get(value.lower(), value) for value in _NUMBER.findall(text)]
    units = [u.lower().rstrip("s") for u in _UNIT.findall(text)]
    if not nums:
        return set()
    if not units:
        units = [""] * len(nums)
    return {(n, units[min(i, len(units) - 1)]) for i, n in enumerate(nums)}


def _critical_tokens(text: str) -> set[str]:
    canonical = re.sub(r"\bas many as\b", "upto", text.lower())
    canonical = re.sub(r"\bup\s+to\b", "upto", canonical)
    canonical = re.sub(r"\bat\s+least\b", "atleast", canonical)
    canonical = re.sub(r"\bat\s+most\b", "atmost", canonical)
    return set(tokens(canonical, keep_stop=True)) & CRITICAL


def _subject(text: str) -> str | None:
    words = tokens(text, keep_stop=True)
    modals = {"may", "must", "can", "could", "will", "shall", "should", "is", "are"}
    for word in words:
        if word in modals:
            return next((candidate for candidate in words[:words.index(word)] if candidate not in {"the", "a", "an"}), None)
    return words[0] if words else None


def _action(text: str) -> str | None:
    words = tokens(text, keep_stop=True)
    modals = {"may", "must", "can", "could", "will", "shall", "should"}
    for index, word in enumerate(words[:-1]):
        if word in modals:
            return next((candidate for candidate in words[index + 1:] if candidate not in {"not", "never", "no"}), None)
    return next((word for word in words if word in {"receive", "take", "approve", "access", "file", "submit", "work", "reimburse", "pay", "request", "ask"}), None)


def _object_terms(text: str) -> set[str]:
    words = tokens(text, keep_stop=True)
    action = _action(text)
    if action is None:
        return set()
    action_index = words.index(action)
    generic = {"be", "a", "an", "the", "to", "up", "at", "least", "most", "within", "before", "after", "not", "never", "no", "only", "may", "must", "should", "will", "can", "could", "each", "day", "week", "month", "year", "hour", "minute", "percent", "submit", "submitted", "file", "filed", "request", "ask"}
    return {word for word in words[action_index + 1:] if word not in generic and not word.isdigit()}


def _within_upper_bound(claim: str, evidence: str, claim_pairs: set[tuple[str, str]], evidence_pairs: set[tuple[str, str]]) -> bool:
    """Whether a claimed quantity is allowed by an explicit evidence maximum."""
    if "upto" not in _critical_tokens(evidence) or len(claim_pairs) != 1 or len(evidence_pairs) != 1:
        return False
    claim_value, claim_unit = next(iter(claim_pairs))
    evidence_value, evidence_unit = next(iter(evidence_pairs))
    return claim_unit == evidence_unit and float(claim_value) <= float(evidence_value)


def _evaluate(claim: str, evidence: str) -> tuple[str, str]:
    claim_tokens, evidence_tokens = _fact_tokens(claim), _fact_tokens(evidence)
    shared = claim_tokens & evidence_tokens
    # A candidate must identify the same subject/action or a substantial shared fact.
    alignment = len(shared) / max(1, len(claim_tokens))
    claim_pairs, evidence_pairs = _number_unit(claim), _number_unit(evidence)
    within_upper_bound = _within_upper_bound(claim, evidence, claim_pairs, evidence_pairs)
    claim_critical, evidence_critical = _critical_tokens(claim), _critical_tokens(evidence)
    same_fact = len(shared) >= 2 and alignment >= 0.35
    same_subject = _subject(claim) == _subject(evidence)
    same_action = _action(claim) == _action(evidence)
    claim_object, evidence_object = _object_terms(claim), _object_terms(evidence)
    same_object = not claim_object or not evidence_object or bool(claim_object & evidence_object)
    same_fact = same_fact and same_subject and same_action and same_object

    if alignment >= 0.82 and _subject(claim) != _subject(evidence):
        return "UNSUPPORTED", "The evidence concerns a different policy subject."

    if same_fact and claim_pairs and evidence_pairs and claim_pairs != evidence_pairs and not within_upper_bound:
        return "CONTRADICTED", "The matching policy fact gives a different quantity or unit."
    if same_fact and bool(claim_critical & {"not", "never", "no", "cannot", "prohibited", "forbidden"}) != bool(evidence_critical & {"not", "never", "no", "cannot", "prohibited", "forbidden"}):
        return "CONTRADICTED", "The matching policy fact has conflicting negation."
    qualifiers_match = claim_critical == evidence_critical or (
        within_upper_bound and (claim_critical - {"upto"}) == (evidence_critical - {"upto"})
    )
    if same_fact and not qualifiers_match:
        return "UNSUPPORTED", "The evidence does not preserve all policy conditions or qualifiers in the claim."
    if alignment >= 0.82:
        return "SUPPORTED", "The evidence aligns with the claim and preserves its checked quantities and qualifiers."
    return "UNSUPPORTED", "The evidence does not establish the claim with sufficient factual alignment."


def check_groundedness(reference: str, answer: str) -> GroundednessResult:
    """Check each answer claim against policy text and return verdicts plus score.

    The lexical retriever returns multiple candidates; only a candidate that
    passes conservative alignment, quantity, and qualifier checks can support.
    """
    claims = extract_claims(answer)
    results: list[ClaimResult] = []
    for claim in claims:
        candidates = retrieve_evidence(reference, claim)
        supported: tuple[str, str] | None = None
        contradicted: tuple[str, str] | None = None
        fallback: tuple[str, str] | None = None
        for excerpt, _score in candidates:
            verdict, reason = _evaluate(claim, excerpt)
            if verdict == "SUPPORTED":
                supported = supported or (excerpt, reason)
            elif verdict == "CONTRADICTED":
                contradicted = contradicted or (excerpt, reason)
            else:
                fallback = fallback or (excerpt, reason)
        if supported and contradicted:
            conflict_excerpt = f"{supported[0]} | {contradicted[0]}"
            results.append(ClaimResult(claim, "UNSUPPORTED", conflict_excerpt, "The reference contains conflicting evidence for this fact, so support cannot be established."))
        elif supported:
            results.append(ClaimResult(claim, "SUPPORTED", supported[0], supported[1]))
        elif contradicted:
            results.append(ClaimResult(claim, "CONTRADICTED", contradicted[0], contradicted[1]))
        elif fallback is None:
            results.append(ClaimResult(claim, "UNSUPPORTED", None, "No relevant evidence was found in the reference."))
        else:
            results.append(ClaimResult(claim, "UNSUPPORTED", fallback[0], fallback[1]))
    score = sum(item.verdict == "SUPPORTED" for item in results) / len(results) if results else 0.0
    return GroundednessResult(results, score)
