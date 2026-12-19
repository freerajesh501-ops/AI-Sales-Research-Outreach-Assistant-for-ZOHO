import pytest

from sales_outreach.gate import apply_rules, decide
from sales_outreach.schemas import FitScreen
from conftest import fit_reply


@pytest.mark.parametrize("statuses, expected", [
    ({"I1": "MET", "I2": "MET", "I3": "MET", "I4": "MET"}, "FIT"),
    ({"I1": "FAILED", "I2": "MET", "I3": "NO_EVIDENCE", "I4": "MET"}, "NOT_A_FIT"),
    ({"I1": "MET", "I2": "MET", "I3": "MET", "I4": "FAILED"}, "NOT_A_FIT"),
    ({"I1": "MET", "I2": "MET", "I3": "NO_EVIDENCE", "I4": "MET"}, "FIT_OPEN_QUESTIONS"),
    ({"I1": "CONFLICTING", "I2": "MET", "I3": "MET", "I4": "MET"}, "FIT_OPEN_QUESTIONS"),
    ({"I1": "NO_EVIDENCE", "I2": "MET", "I3": "NO_EVIDENCE", "I4": "MET"}, "INSUFFICIENT_INFO"),
    # No evidence of a competing contract means I4 is met.
    ({"I1": "MET", "I2": "MET", "I3": "MET", "I4": "NO_EVIDENCE"}, "FIT"),
    # A missing criterion counts as no evidence.
    ({"I2": "MET", "I3": "MET", "I4": "MET"}, "FIT_OPEN_QUESTIONS"),
])
def test_rules(statuses, expected):
    assert apply_rules(statuses)[0] == expected


def test_rules_win_over_model():
    fit = FitScreen(**fit_reply({"I1": "MET", "I2": "MET", "I3": "MET", "I4": "MET"}, "FIT_OPEN_QUESTIONS"))
    result = decide(fit)
    assert result.verdict == "FIT"
    assert result.model_verdict == "FIT_OPEN_QUESTIONS"
    assert not result.agrees


def test_paths_block_drafts():
    fit = FitScreen(**fit_reply({"I1": "FAILED", "I2": "MET", "I3": "MET", "I4": "MET"}, "NOT_A_FIT"))
    assert decide(fit).path == {"pain_points": False, "drafts": False, "next_action": "CLOSE_NO_OUTREACH"}
