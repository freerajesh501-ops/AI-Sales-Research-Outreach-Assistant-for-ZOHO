"""Paths, runtime settings and the limits every draft is checked against."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"

ACCOUNTS_PATH = DATA_DIR / "accounts.json"
PRODUCT_PATH = DATA_DIR / "product_sheet.json"

# "gemini-flash-latest" is an alias that Google keeps pointing at the current Flash model,
# so the app keeps working when an older model version is retired.
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
DEFAULT_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0.2"))

# ICP: the four criteria every account is screened against.
ICP = {
    "I1": "100 to 1,000 employees (both ends included)",
    "I2": "Operates in India",
    "I3": "B2B sales or field team of 10 or more people (existing staff only; open vacancies are not added)",
    "I4": "No multi-year agreement with a competing CRM vendor",
}

# Format limits, shared by the prompts and the checks so they can never drift apart.
SUBJECT_MAX_WORDS = 8
CONNECTION_NOTE_MAX_CHARS = 200
FOLLOW_UP_MAX_WORDS = 60
CONNECTION_NOTE_MAX_FACTS = 1

TONES: dict[str, dict] = {
    "CONSULTATIVE": {
        "label": "Consultative",
        "salutation": "Hi {first_name},",
        "email_max_words": 150,
        "max_facts": 3,
        "cta": "One open question about how they handle the problem today, then offer a short note with ideas.",
        "sign_off": "Best regards,",
        "style": "Warm and curious. Lead with their situation, ask one question, no pressure.",
    },
    "FORMAL_BRIEF": {
        "label": "Formal and brief",
        "salutation": "Dear {name_with_title},",
        "email_max_words": 110,
        "max_facts": 2,
        "cta": "Request one 15-minute call at a time that suits them.",
        "sign_off": "Regards,",
        "style": "Formal, short sentences, no small talk, no contractions.",
    },
    "DIRECT_PEER": {
        "label": "Direct, peer to peer",
        "salutation": "Hi {first_name},",
        "email_max_words": 90,
        "max_facts": 2,
        "cta": "A yes-or-no question: is a 10-minute call worth it?",
        "sign_off": "Thanks,",
        "style": "Plain and direct, like one sales leader writing to another. Short.",
    },
}

AVOIDED_PHRASES = [
    "i hope this email finds you well",
    "i hope this finds you well",
    "just checking in",
    "just following up",
    "touching base",
    "circle back",
    "game-changer",
    "game changer",
    "revolutionary",
    "cutting-edge",
    "synergy",
    "guaranteed",
    "best-in-class",
    "world-class",
    "don't miss out",
    "act now",
    "limited time",
    "i'd love to pick your brain",
    "quick question",
]

HEDGING_WORDS = ["maybe", "perhaps", "possibly", "might be able to"]
