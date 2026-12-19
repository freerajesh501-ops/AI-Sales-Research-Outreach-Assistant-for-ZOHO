"""Structured outputs. Gemini is asked to reply in these shapes (JSON schema output), so every
step parses into a typed object the code can check instead of free text it has to trust."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Criterion = Literal["I1", "I2", "I3", "I4"]
CriterionStatus = Literal["MET", "FAILED", "NO_EVIDENCE", "CONFLICTING"]
Verdict = Literal["FIT", "FIT_OPEN_QUESTIONS", "INSUFFICIENT_INFO", "NOT_A_FIT"]
Confidence = Literal["HIGH", "MEDIUM", "LOW"]
ClaimLabel = Literal["SUPPORTED", "OUTDATED", "CONFLICTING", "UNSUPPORTED"]


class CriterionResult(BaseModel):
    criterion: Criterion
    status: CriterionStatus
    evidence: str = Field(description="The fact that decides this criterion, or 'none found'.")
    source_ids: list[str] = Field(default_factory=list)


class FitScreen(BaseModel):
    summary: str = Field(description="Two or three sentences about the account, each fact with its source ID.")
    criteria: list[CriterionResult]
    verdict: Verdict
    verdict_reason: str
    superseded_sources: list[str] = Field(
        default_factory=list, description="Facts that a newer source replaces, e.g. 'ACC-1-S1 branch count replaced by ACC-1-S2'.")
    open_questions: list[str] = Field(default_factory=list)


class PainPoint(BaseModel):
    statement: str
    source_ids: list[str]
    confidence: Confidence
    reasoning: str


class PainPoints(BaseModel):
    pain_points: list[PainPoint] = Field(description="At most three, strongest first.")
    insufficient_evidence: list[str] = Field(
        default_factory=list, description="Areas where the sources are too thin to infer a pain point.")


class FactUsed(BaseModel):
    text: str
    source_id: str


class EmailDraft(BaseModel):
    subject: str
    body: str = Field(description="Salutation line, body paragraphs with source IDs in square brackets, sign-off line and sender name.")
    facts_used: list[FactUsed]
    product_lines_used: list[str] = Field(default_factory=list, description="Product sheet IDs used, e.g. P1.")


class LinkedInVariant(BaseModel):
    text: str
    facts_used: list[FactUsed]


class LinkedInDrafts(BaseModel):
    v1_connection_note: LinkedInVariant
    v2_follow_up: LinkedInVariant
    v3_alt_tone_note: LinkedInVariant


class Claim(BaseModel):
    draft: str = Field(description="Which draft: EMAIL, V1, V2 or V3.")
    exact_words: str = Field(description="The claim as it appears in the draft.")
    source_id: str = Field(description="Source or product-sheet ID that backs it, or 'NONE'.")
    quote: str = Field(description="Words copied exactly from that source, or empty if none.")
    label: ClaimLabel
    reason: str


class ClaimCheck(BaseModel):
    claims: list[Claim]
