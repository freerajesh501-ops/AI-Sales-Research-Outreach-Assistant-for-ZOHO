"""The fit gate. The model reports each criterion; the verdict is decided here, in code, by fixed rules.
If the model's own verdict disagrees with the rules, the rules win and the difference is flagged."""

from __future__ import annotations

from dataclasses import dataclass

from .schemas import FitScreen

UNKNOWN = {"NO_EVIDENCE", "CONFLICTING"}

# What each verdict allows the workflow to do next.
PATHS = {
    "FIT": {"pain_points": True, "drafts": True, "next_action": "PENDING_HUMAN_REVIEW"},
    "FIT_OPEN_QUESTIONS": {"pain_points": True, "drafts": True, "next_action": "PENDING_HUMAN_REVIEW"},
    "INSUFFICIENT_INFO": {"pain_points": True, "drafts": False, "next_action": "REQUEST_MORE_RESEARCH"},
    "NOT_A_FIT": {"pain_points": False, "drafts": False, "next_action": "CLOSE_NO_OUTREACH"},
}


@dataclass
class GateResult:
    verdict: str
    model_verdict: str
    rule: str
    agrees: bool
    missing: list[str]

    @property
    def path(self) -> dict:
        return PATHS[self.verdict]


def apply_rules(statuses: dict[str, str]) -> tuple[str, str]:
    """Verdict and the rule that produced it, from criterion statuses I1..I4."""
    for c in ("I1", "I2", "I3", "I4"):
        if c not in statuses:
            statuses = {**statuses, c: "NO_EVIDENCE"}

    failed = [c for c, s in statuses.items() if s == "FAILED"]
    if failed:
        return "NOT_A_FIT", f"{', '.join(sorted(failed))} failed"

    # I4 only fails on evidence of a competing contract; no evidence counts as met.
    unknown = [c for c in ("I1", "I2", "I3") if statuses[c] in UNKNOWN]
    if not unknown:
        return "FIT", "all four criteria met"
    if len(unknown) == 1:
        return "FIT_OPEN_QUESTIONS", f"{unknown[0]} has no clear evidence"
    return "INSUFFICIENT_INFO", f"{', '.join(unknown)} have no clear evidence"


def decide(fit: FitScreen) -> GateResult:
    statuses = {c.criterion: c.status for c in fit.criteria}
    verdict, rule = apply_rules(statuses)
    missing = [c for c in ("I1", "I2", "I3") if statuses.get(c, "NO_EVIDENCE") in UNKNOWN]
    return GateResult(verdict=verdict, model_verdict=fit.verdict, rule=rule,
                      agrees=verdict == fit.verdict, missing=missing)
