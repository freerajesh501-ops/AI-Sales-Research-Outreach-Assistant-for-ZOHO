"""Prompt library: one shared system instruction and five task templates.

Templates are filled only through their placeholders, so every account gets the same instructions.
"""

from __future__ import annotations

from .config import (
    AVOIDED_PHRASES,
    CONNECTION_NOTE_MAX_CHARS,
    CONNECTION_NOTE_MAX_FACTS,
    FOLLOW_UP_MAX_WORDS,
    ICP,
    SUBJECT_MAX_WORDS,
    TONES,
)

SYSTEM_INSTRUCTION = f"""ROLE
You are a sales research assistant for a mid-market B2B sales team selling a CRM. You prepare research and draft outreach; a human analyst and the sales rep review everything before anything is sent.

TASK
Do only the step the user message asks for: fit screen, pain points, email draft, LinkedIn drafts or claim check.

SCOPE
- Use only the sources and product-sheet lines pasted in the user message. Never use outside knowledge about the company, its people, its market or its competitors.
- An undated source is older than any dated source. When a newer source changes a fact, the newer fact wins and the old one is outdated.
- An anonymous or unnamed source never counts as evidence for anything.
- A company praising itself (for example "India's most trusted") is not evidence for the praise. Plain facts in the same sentence or source still count.
- If something you need is not in the sources, write NOT IN SOURCES instead of guessing.

FORMAT
- Put the source ID in square brackets right after every statement about the prospect, for example [ACC-1-S2]. Product statements carry their product-sheet ID, for example [P1].
- Reply in the JSON shape requested.

TONE
Follow the tone rules given in the user message exactly: word limits, fact limits, salutation, call to action and sign-off.

GUARDRAILS
1. Never invent numbers, metrics, results, customer names or case studies.
2. Never mention competitors by name.
3. Never mention prices, discounts, free trials or guarantees.
4. Never use emoji.
5. Never use hedging words (maybe, perhaps, possibly).
6. Never ask for, guess or use personal data beyond the contact's name and role given in the sources.
7. Never use these phrases: {", ".join(AVOIDED_PHRASES)}.
"""

RULE_CARD = """SOURCE-CHECK RULE CARD
Labels:
- SUPPORTED: a source states it, and no newer source changes it.
- OUTDATED: a source states it, but a newer source gives a different value.
- CONFLICTING: two sources of similar date disagree and neither is clearly newer.
- UNSUPPORTED: no source states it, the only source is anonymous, it is self-praise, or it is a number derived with wrong or mixed inputs.
Rules:
(i) Undated sources are older than dated ones; the newer value wins.
(ii) Two different values with no clear newer source are CONFLICTING. Drop the claim, or state only what both sources share.
(iii) Anonymous sources are UNSUPPORTED whatever they say. Do not hint at them.
(iv) A company's superlative about itself is UNSUPPORTED as fact; plain facts in the same source are judged on their own.
(v) A derived number is SUPPORTED only if every input is SUPPORTED, the inputs measure the same thing, and the arithmetic is correct. Vacancies are never added to headcount.
"""


def tone_rules(tone: str) -> str:
    t = TONES[tone]
    return (
        f"Tone setting: {tone} ({t['label']})\n"
        f"- Style: {t['style']}\n"
        f"- Salutation: {t['salutation']}\n"
        f"- Email body: at most {t['email_max_words']} words (between the salutation and the sign-off, not counting source IDs)\n"
        f"- Prospect-specific facts per email: at most {t['max_facts']}. A sentence with two figures or two events counts as two facts.\n"
        f"- Call to action: {t['cta']} Exactly one call to action.\n"
        f"- Sign-off: {t['sign_off']}\n"
        "- Order: the prospect's situation first, then what the product does about it, then the call to action. Never open with yourself or your company."
    )


def icp_block() -> str:
    return "\n".join(f"- {k}: {v}" for k, v in ICP.items())


def t1_fit_screen(sources: str) -> str:
    return f"""STEP: FIT SCREEN (T1)

CONTEXT
Ideal customer profile (ICP):
{icp_block()}

SOURCES
{sources}

INSTRUCTION
1. Write a short account summary, every fact with its source ID.
2. For each criterion I1 to I4, give one status: MET, FAILED, NO_EVIDENCE or CONFLICTING, the deciding fact and its source IDs.
   - I1: if sources give different headcounts and all of them fall inside the range, it is MET. If they fall on both sides of a limit, it is CONFLICTING.
   - I3: count existing staff only. Open vacancies are never added.
   - I4: MET unless a source shows a multi-year agreement with a competing CRM vendor. An old in-house or desktop system is not such an agreement.
3. Name any fact that a newer source replaces.
4. Give one verdict using these rules, in order:
   - Any criterion FAILED -> NOT_A_FIT
   - All four MET -> FIT
   - Exactly one of I1 to I3 is NO_EVIDENCE or CONFLICTING -> FIT_OPEN_QUESTIONS
   - Two or more of I1 to I3 are NO_EVIDENCE or CONFLICTING -> INSUFFICIENT_INFO

CONSTRAINTS
Use only the sources above. Anonymous sources decide nothing.
"""


def t2_pain_points(sources: str, verdict: str) -> str:
    return f"""STEP: PAIN POINTS (T2)

CONTEXT
Fit verdict: {verdict}
The product is a CRM for sales and field teams.

SOURCES
{sources}

INSTRUCTION
Infer up to three sales or field-team pain points this CRM could address, strongest first. For each: a one-sentence statement, its source IDs, a confidence and one line of reasoning.
- HIGH: a source states the problem directly (for example "orders are typed into Excel at the end of each day").
- MEDIUM: a source states a fact that strongly implies the problem.
- LOW: an indirect hint only.
List any area where the sources are too thin under insufficient_evidence instead of guessing.

CONSTRAINTS
Use only the sources above. No anonymous sources. No outside knowledge of the sector.
"""


def t3_email(sources: str, research: str, product: str, tone: str, contact: str, salutation: str, sender: str) -> str:
    return f"""STEP: OUTREACH EMAIL (T3)

CONTEXT
Contact: {contact}
Use this salutation line exactly: {salutation}
Sender (write after the sign-off): {sender}

RESEARCH (already checked)
{research}

PRODUCT SHEET (the only product statements you may make)
{product}

SOURCES
{sources}

TONE RULES
{tone_rules(tone)}

INSTRUCTION
Write one cold email to the contact about the strongest pain point.

FORMAT
- Subject line: at most {SUBJECT_MAX_WORDS} words, no source IDs, no question bait.
- Body: salutation line, paragraphs, sign-off line, sender name and role.
- Source ID in square brackets after every prospect fact and every product statement.
- List every prospect fact you used in facts_used, and every product line in product_lines_used.

CONSTRAINTS
Follow the tone rules and the system guardrails. Product statements must match a product-sheet line in meaning; do not add features.
"""


def t4_linkedin(sources: str, research: str, product: str, tone: str, alt_tone: str, first_name: str, sender: str) -> str:
    return f"""STEP: LINKEDIN VARIANTS (T4)

CONTEXT
Contact first name: {first_name}
Sender: {sender}

RESEARCH (already checked)
{research}

PRODUCT SHEET
{product}

SOURCES
{sources}

MAIN TONE RULES
{tone_rules(tone)}

ALTERNATIVE TONE RULES (for V3 only)
{tone_rules(alt_tone)}

INSTRUCTION
Write three LinkedIn messages:
- V1: connection note in the main tone. At most {CONNECTION_NOTE_MAX_CHARS} characters including spaces and source IDs. At most {CONNECTION_NOTE_MAX_FACTS} prospect fact.
- V2: follow-up message in the main tone, sent after they accept. At most {FOLLOW_UP_MAX_WORDS} words, not counting source IDs. Prospect facts: no more than the main tone's per-email limit.
- V3: connection note in the alternative tone. Same limits as V1.
Each message uses the tone's salutation (first name only is fine on LinkedIn), one call to action and the tone's sign-off.
List each message's prospect facts in its facts_used.

CONSTRAINTS
Source ID after every prospect fact and product statement. Follow the system guardrails.
"""


def claim_check(sources: str, product: str, drafts: str) -> str:
    return f"""STEP: CLAIM CHECK

{RULE_CARD}

SOURCES
{sources}

PRODUCT SHEET
{product}

DRAFTS
{drafts}

INSTRUCTION
List every factual claim in the drafts about the prospect or the product, one row each. For each: which draft, the exact words, the source or product ID that backs it, a quote copied exactly from that source (word for word, no paraphrase), a label from the rule card, and one line of reason. Greetings, sign-offs and questions are not claims.
"""
