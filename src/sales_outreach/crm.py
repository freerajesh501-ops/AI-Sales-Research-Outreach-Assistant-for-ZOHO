"""The CRM-ready row: 15 fields per account, written only after a human has reviewed the drafts."""

from __future__ import annotations

import csv
import io
from datetime import date

from .pipeline import AccountRun

FIELDS = [
    "Account_ID", "Account_Name", "City", "Sector", "Fit_Verdict", "Fit_Evidence_Sources",
    "Contact_Role", "Tone_Setting", "Primary_Pain_Point", "Pain_Point_Confidence",
    "Email_Decision", "LinkedIn_Variants_Approved", "Flagged_Claims_Found", "Next_Action", "Reviewed_On",
]

DECISIONS = ("APPROVE", "EDIT", "REJECT")


def next_action(run: AccountRun, email_decision: str | None) -> str:
    base = run.next_action
    if base != "PENDING_HUMAN_REVIEW":
        return base
    if email_decision in ("APPROVE", "EDIT"):
        return "READY_FOR_REP_TO_SEND"
    if email_decision == "REJECT":
        return "REDRAFT_REQUIRED"
    return "PENDING_HUMAN_REVIEW"


def build_row(run: AccountRun, decisions: dict[str, str] | None = None, reviewed_on: date | None = None) -> dict:
    """decisions: {'EMAIL': 'APPROVE'|'EDIT'|'REJECT', 'V1': ..., 'V2': ..., 'V3': ...}"""
    decisions = decisions or {}
    a = run.account
    drafted = run.email is not None
    evidence = sorted({s for c in (run.fit.criteria if run.fit else []) if c.status in ("MET", "FAILED") for s in c.source_ids})
    top = run.pain_points.pain_points[0] if run.pain_points and run.pain_points.pain_points else None
    email_decision = decisions.get("EMAIL") if drafted else None
    approved_li = sum(1 for v in ("V1", "V2", "V3") if decisions.get(v) in ("APPROVE", "EDIT")) if drafted else 0
    reviewed = drafted and email_decision is not None

    return {
        "Account_ID": a.id,
        "Account_Name": a.name,
        "City": a.city,
        "Sector": a.sector,
        "Fit_Verdict": run.gate.verdict if run.gate else "NOT_RUN",
        "Fit_Evidence_Sources": ";".join(evidence),
        "Contact_Role": a.contact.get("role", "NOT_SUPPLIED"),
        "Tone_Setting": run.tone if drafted else "NOT_APPLICABLE",
        "Primary_Pain_Point": f"{top.statement} [{', '.join(top.source_ids)}]" if top else "NONE",
        "Pain_Point_Confidence": top.confidence if top else "NONE",
        "Email_Decision": {"APPROVE": "APPROVED", "EDIT": "EDITED_APPROVED", "REJECT": "REJECTED"}.get(
            email_decision, "PENDING" if drafted else "NOT_DRAFTED"),
        "LinkedIn_Variants_Approved": approved_li,
        "Flagged_Claims_Found": len(run.flagged_claims) if drafted else "NA",
        "Next_Action": next_action(run, email_decision),
        "Reviewed_On": (reviewed_on or date.today()).isoformat() if (reviewed or not drafted) else "",
    }


def to_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()
