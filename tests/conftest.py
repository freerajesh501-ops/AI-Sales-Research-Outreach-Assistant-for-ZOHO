from __future__ import annotations

import pytest

from sales_outreach.accounts import load_accounts, load_product_sheet


class FakeClient:
    """Stands in for Gemini in tests. Returns the next scripted reply for each schema."""

    model_name = "fake-model"

    def __init__(self, replies: dict[str, list[dict]]):
        self.replies = {k: list(v) for k, v in replies.items()}
        self.calls: list[str] = []

    def generate(self, system_instruction, prompt, schema):
        self.calls.append(schema.__name__)
        return schema(**self.replies[schema.__name__].pop(0))


def fit_reply(statuses: dict[str, str], verdict: str) -> dict:
    return {
        "summary": "Test summary [ACC-1-S2].",
        "criteria": [{"criterion": c, "status": s, "evidence": "test", "source_ids": ["ACC-1-S2"]} for c, s in statuses.items()],
        "verdict": verdict,
        "verdict_reason": "test",
    }


@pytest.fixture(scope="session")
def accounts():
    return {a.id: a for a in load_accounts()}


@pytest.fixture(scope="session")
def product():
    return load_product_sheet()


@pytest.fixture
def fake():
    return FakeClient
