"""Deterministic checks. The model's own counts are never trusted: every limit is recounted here,
and every quote the claim check gives is matched against the real source text."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .accounts import Account, ProductSheet, lookup_text
from .config import (
    AVOIDED_PHRASES,
    CONNECTION_NOTE_MAX_CHARS,
    CONNECTION_NOTE_MAX_FACTS,
    FOLLOW_UP_MAX_WORDS,
    HEDGING_WORDS,
    SUBJECT_MAX_WORDS,
    TONES,
)
from .schemas import Claim, EmailDraft, LinkedInDrafts, LinkedInVariant

ID_PATTERN = re.compile(r"\[([A-Z]+-\d+-S\d+|P\d+)\]")
PROSPECT_ID = re.compile(r"\[([A-Z]+-\d+-S\d+)\]")
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]")


@dataclass
class Check:
    name: str
    passed: bool
    detail: str


def strip_ids(text: str) -> str:
    return re.sub(r"\s*" + ID_PATTERN.pattern, "", text)


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’.,&/-]*", strip_ids(text)))


def normalise(text: str) -> str:
    text = text.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"[^a-z0-9%]+", " ", text).strip()


def email_body(body: str, sign_off: str) -> str:
    """Text between the salutation line (first non-empty line) and the sign-off line."""
    lines = [ln for ln in body.strip().splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    inner = lines[1:]
    for i, ln in enumerate(inner):
        if ln.strip().lower() == sign_off.lower():
            return "\n".join(inner[:i])
    return "\n".join(inner)


def _style_checks(text: str, account: Account, product: ProductSheet) -> list[Check]:
    lower = text.lower()
    found = [p for p in AVOIDED_PHRASES if p in lower]
    hedges = [h for h in HEDGING_WORDS if re.search(rf"\b{re.escape(h)}\b", lower)]
    cited = ID_PATTERN.findall(text)
    unknown = sorted({c for c in cited if lookup_text(c, account, product) is None})
    anonymous = sorted({
        s.id for s in account.sources
        if s.id in cited and ("anonymous" in s.type.lower() or "anonymous" in s.text.lower())
    })
    return [
        Check("No avoided phrases", not found, ", ".join(found) or "none found"),
        Check("No hedging words", not hedges, ", ".join(hedges) or "none found"),
        Check("No emoji", not EMOJI.search(text), "none found" if not EMOJI.search(text) else "emoji found"),
        Check("Every cited ID exists", not unknown, ", ".join(unknown) or f"{len(set(cited))} IDs, all real"),
        Check("No anonymous source cited", not anonymous, ", ".join(anonymous) or "none cited"),
        Check("No NOT IN SOURCES gaps", "not in sources" not in lower,
              "gap left for a human" if "not in sources" in lower else "none"),
    ]


def fact_count(text: str, declared: int) -> int:
    """At least as many facts as the model declared, or as distinct prospect citations, whichever is larger."""
    return max(declared, len(PROSPECT_ID.findall(text)))


def check_email(draft: EmailDraft, tone: str, salutation: str, account: Account, product: ProductSheet) -> list[Check]:
    rules = TONES[tone]
    subject_words = word_count(draft.subject)
    body = email_body(draft.body, rules["sign_off"])
    body_words = word_count(body)
    facts = fact_count(body, len(draft.facts_used))
    first_line = next((ln.strip() for ln in draft.body.splitlines() if ln.strip()), "")
    checks = [
        Check("Subject length", subject_words <= SUBJECT_MAX_WORDS, f"{subject_words} of {SUBJECT_MAX_WORDS} words"),
        Check("No source IDs in subject", not ID_PATTERN.search(draft.subject), "clean" if not ID_PATTERN.search(draft.subject) else "IDs found"),
        Check("Body length", body_words <= rules["email_max_words"], f"{body_words} of {rules['email_max_words']} words"),
        Check("Prospect facts", facts <= rules["max_facts"], f"{facts} of {rules['max_facts']}"),
        Check("Salutation", first_line == salutation, f"'{first_line}' (expected '{salutation}')"),
        Check("Sign-off", any(ln.strip().lower() == rules["sign_off"].lower() for ln in draft.body.splitlines()),
              f"needs a line '{rules['sign_off']}'"),
    ]
    return checks + _style_checks(draft.subject + "\n" + draft.body, account, product)


def _check_note(name: str, v: LinkedInVariant, account: Account, product: ProductSheet) -> list[Check]:
    chars = len(v.text)
    facts = fact_count(v.text, len(v.facts_used))
    return [
        Check(f"{name} length", chars <= CONNECTION_NOTE_MAX_CHARS, f"{chars} of {CONNECTION_NOTE_MAX_CHARS} characters"),
        Check(f"{name} prospect facts", facts <= CONNECTION_NOTE_MAX_FACTS, f"{facts} of {CONNECTION_NOTE_MAX_FACTS}"),
    ] + [Check(f"{name}: {c.name}", c.passed, c.detail) for c in _style_checks(v.text, account, product)]


def check_linkedin(drafts: LinkedInDrafts, tone: str, account: Account, product: ProductSheet) -> dict[str, list[Check]]:
    v2 = drafts.v2_follow_up
    v2_words = word_count(v2.text)
    v2_facts = fact_count(v2.text, len(v2.facts_used))
    limit = TONES[tone]["max_facts"]
    return {
        "V1": _check_note("V1", drafts.v1_connection_note, account, product),
        "V2": [
            Check("V2 length", v2_words <= FOLLOW_UP_MAX_WORDS, f"{v2_words} of {FOLLOW_UP_MAX_WORDS} words"),
            Check("V2 prospect facts", v2_facts <= limit, f"{v2_facts} of {limit}"),
        ] + [Check(f"V2: {c.name}", c.passed, c.detail) for c in _style_checks(v2.text, account, product)],
        "V3": _check_note("V3", drafts.v3_alt_tone_note, account, product),
    }


@dataclass
class VerifiedClaim:
    claim: Claim
    label: str          # final label after verification
    quote_found: bool
    note: str


def verify_claims(claims: list[Claim], account: Account, product: ProductSheet) -> list[VerifiedClaim]:
    """Downgrade any claim whose quote is not really in its source, or whose source is anonymous."""
    out = []
    for c in claims:
        src = lookup_text(c.source_id, account, product) if c.source_id and c.source_id != "NONE" else None
        src_meta = next((s for s in account.sources if s.id == c.source_id), None)
        anonymous = bool(src_meta and "anonymous" in (src_meta.type + src_meta.text).lower())
        found = bool(src and c.quote and normalise(c.quote) in normalise(src))
        if src is None:
            out.append(VerifiedClaim(c, "UNSUPPORTED", False, "no source given"))
        elif anonymous:
            out.append(VerifiedClaim(c, "UNSUPPORTED", found, "anonymous source never counts"))
        elif not found:
            out.append(VerifiedClaim(c, "UNSUPPORTED", False, f"quote not found in {c.source_id}"))
        else:
            out.append(VerifiedClaim(c, c.label, True, c.reason))
    return out
