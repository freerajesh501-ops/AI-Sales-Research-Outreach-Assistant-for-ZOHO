"""The workflow: fit screen -> gate -> pain points -> drafts -> checks -> claim check.
The gate decides which steps may run; no draft is ever written for an account the rules hold or stop."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from . import prompts
from .accounts import Account, ProductSheet
from .checks import Check, VerifiedClaim, check_email, check_linkedin, verify_claims
from .config import TONES
from .gate import GateResult, decide
from .llm import LLMClient
from .schemas import ClaimCheck, EmailDraft, FitScreen, LinkedInDrafts, PainPoints

RESEARCH_HINTS = {
    "I1": "Headcount: a company registry filing, an industry directory or a dated news article",
    "I2": "Indian operations: an address, plant or branch location on the website or in a filing",
    "I3": "Size of the existing sales or field team: a job posting, annual report or news article",
}


@dataclass
class AccountRun:
    account: Account
    tone: str
    alt_tone: str
    fit: FitScreen | None = None
    gate: GateResult | None = None
    pain_points: PainPoints | None = None
    email: EmailDraft | None = None
    email_checks: list[Check] = field(default_factory=list)
    linkedin: LinkedInDrafts | None = None
    linkedin_checks: dict[str, list[Check]] = field(default_factory=dict)
    claims: list[VerifiedClaim] = field(default_factory=list)
    research_request: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    model_calls: int = 0

    @property
    def next_action(self) -> str:
        if self.gate is None:
            return "NOT_RUN"
        if self.gate.path["drafts"] and not self.account.has_contact:
            return "REQUEST_CONTACT"
        return self.gate.path["next_action"]

    @property
    def flagged_claims(self) -> list[VerifiedClaim]:
        return [c for c in self.claims if c.label != "SUPPORTED"]

    @property
    def failed_checks(self) -> list[Check]:
        all_checks = list(self.email_checks) + [c for cs in self.linkedin_checks.values() for c in cs]
        return [c for c in all_checks if not c.passed]


def default_alt_tone(tone: str) -> str:
    return "CONSULTATIVE" if tone == "DIRECT_PEER" else "DIRECT_PEER"


def salutation_for(tone: str, contact: dict) -> str:
    name = contact.get("name", "")
    parts = name.split()
    titled = f"{parts[0]} {parts[-1]}" if len(parts) >= 2 else name
    return TONES[tone]["salutation"].format(first_name=contact.get("first_name", name), name_with_title=titled)


def research_summary(fit: FitScreen, pains: PainPoints | None) -> str:
    lines = [f"Summary: {fit.summary}"]
    for c in fit.criteria:
        lines.append(f"{c.criterion} {c.status}: {c.evidence} {' '.join('[' + s + ']' for s in c.source_ids)}")
    if fit.superseded_sources:
        lines.append("Outdated facts (do not use): " + "; ".join(fit.superseded_sources))
    if pains:
        for i, p in enumerate(pains.pain_points, 1):
            lines.append(f"Pain point {i} ({p.confidence}): {p.statement} {' '.join('[' + s + ']' for s in p.source_ids)}")
    return "\n".join(lines)


def drafts_text(email: EmailDraft, li: LinkedInDrafts) -> str:
    return (f"EMAIL\nSubject: {email.subject}\n{email.body}\n\n"
            f"V1\n{li.v1_connection_note.text}\n\nV2\n{li.v2_follow_up.text}\n\nV3\n{li.v3_alt_tone_note.text}")


def run_account(
    client: LLMClient,
    account: Account,
    product: ProductSheet,
    tone: str = "CONSULTATIVE",
    alt_tone: str | None = None,
    progress: Callable[[str], None] = lambda _: None,
) -> AccountRun:
    run = AccountRun(account=account, tone=tone, alt_tone=alt_tone or default_alt_tone(tone))
    sources = account.render_sources()
    system = prompts.SYSTEM_INSTRUCTION

    progress("Fit screen (T1)")
    run.fit = client.generate(system, prompts.t1_fit_screen(sources), FitScreen)
    run.model_calls += 1
    run.gate = decide(run.fit)
    if not run.gate.agrees:
        run.notes.append(f"The model said {run.gate.model_verdict}; the rules give {run.gate.verdict} ({run.gate.rule}). The rules win.")
    run.research_request = [f"{c}: {RESEARCH_HINTS[c]}" for c in run.gate.missing]

    if not run.gate.path["pain_points"]:
        run.notes.append("Stopped at the fit gate: no pain points or drafts for an account that is not a fit.")
        return run

    progress("Pain points (T2)")
    run.pain_points = client.generate(system, prompts.t2_pain_points(sources, run.gate.verdict), PainPoints)
    run.model_calls += 1

    if not run.gate.path["drafts"]:
        run.notes.append("Held for research: no drafts until the missing facts are found.")
        return run
    if not account.has_contact:
        run.notes.append("No contact in the sources: drafts wait until the sales team supplies one.")
        return run

    research = research_summary(run.fit, run.pain_points)
    product_text = product.render()
    sender = f"{product.sender['name']}, {product.sender['role']}"
    salutation = salutation_for(tone, account.contact)

    progress("Email draft (T3)")
    run.email = client.generate(system, prompts.t3_email(
        sources, research, product_text, tone,
        f"{account.contact['name']}, {account.contact['role']}, {account.name}", salutation, sender), EmailDraft)
    run.model_calls += 1
    run.email_checks = check_email(run.email, tone, salutation, account, product)

    progress("LinkedIn variants (T4)")
    run.linkedin = client.generate(system, prompts.t4_linkedin(
        sources, research, product_text, tone, run.alt_tone, account.contact["first_name"], sender), LinkedInDrafts)
    run.model_calls += 1
    run.linkedin_checks = check_linkedin(run.linkedin, tone, account, product)

    progress("Claim check")
    check = client.generate(system, prompts.claim_check(sources, product_text, drafts_text(run.email, run.linkedin)), ClaimCheck)
    run.model_calls += 1
    run.claims = verify_claims(check.claims, account, product)
    return run
