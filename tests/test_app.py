"""Smoke test of the Streamlit app with a fake model, so the UI is checked without an API key."""

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

from test_pipeline import CLAIMS, EMAIL, LINKEDIN, PAINS  # noqa: E402
from conftest import FakeClient, fit_reply  # noqa: E402


class AppFake(FakeClient):
    def __init__(self, api_key=None, model=None):
        super().__init__({
            "FitScreen": [fit_reply({"I1": "MET", "I2": "MET", "I3": "MET", "I4": "MET"}, "FIT")],
            "PainPoints": [PAINS], "EmailDraft": [EMAIL], "LinkedInDrafts": [LINKEDIN], "ClaimCheck": [CLAIMS],
        })


def test_app_runs_review_and_saves(monkeypatch):
    import sales_outreach.llm as llm

    monkeypatch.setattr(llm, "GeminiClient", AppFake)
    at = st_testing.AppTest.from_file("../app.py", default_timeout=30).run()
    assert not at.exception
    at.text_input[0].set_value("test-key").run()
    at.button[0].click().run()          # Run workflow
    assert not at.exception
    assert any("FIT" in m.value for m in at.markdown)

    for label in ("EMAIL", "V1", "V2", "V3"):
        box = next(s for s in at.selectbox if s.label == label)
        box.set_value("APPROVE").run()
    save = next(b for b in at.button if b.label == "Save review to CRM log")
    save.click().run()
    assert not at.exception
    assert "ACC-1" in at.session_state["crm"]
    assert at.session_state["crm"]["ACC-1"]["Next_Action"] == "READY_FOR_REP_TO_SEND"
