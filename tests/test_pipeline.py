from datetime import date

from sales_outreach.crm import FIELDS, build_row, to_csv
from sales_outreach.pipeline import run_account, salutation_for
from conftest import fit_reply

ALL_MET = {"I1": "MET", "I2": "MET", "I3": "MET", "I4": "MET"}
PAINS = {"pain_points": [{"statement": "Orders are typed into Excel each evening.", "source_ids": ["ACC-1-S3"],
                          "confidence": "HIGH", "reasoning": "stated"}], "insufficient_evidence": []}
EMAIL = {"subject": "Chemist orders without retyping",
         "body": "Hi Nandini,\n\nOrders arrive over WhatsApp [ACC-1-S3]. The CRM captures them [P3]. "
                 "How do branches manage this now?\n\nBest regards,\nAarav Sen, Account Executive",
         "facts_used": [{"text": "orders over WhatsApp", "source_id": "ACC-1-S3"}], "product_lines_used": ["P3"]}
NOTE = {"text": "Hi Nandini, orders arrive over WhatsApp [ACC-1-S3]. Open to a short note on capturing them? Best regards,",
        "facts_used": [{"text": "WhatsApp orders", "source_id": "ACC-1-S3"}]}
LINKEDIN = {"v1_connection_note": NOTE, "v2_follow_up": NOTE, "v3_alt_tone_note": NOTE}
CLAIMS = {"claims": [{"draft": "EMAIL", "exact_words": "Orders arrive over WhatsApp", "source_id": "ACC-1-S3",
                      "quote": "Orders from chemists currently arrive over WhatsApp", "label": "SUPPORTED", "reason": "stated"}]}


def test_not_a_fit_stops_after_one_call(fake, accounts, product):
    client = fake({"FitScreen": [fit_reply({**ALL_MET, "I1": "FAILED"}, "NOT_A_FIT")]})
    run = run_account(client, accounts["ACC-4"], product)
    assert client.calls == ["FitScreen"]
    assert run.email is None and run.pain_points is None
    assert run.next_action == "CLOSE_NO_OUTREACH"


def test_insufficient_info_gets_pain_points_but_no_drafts(fake, accounts, product):
    client = fake({"FitScreen": [fit_reply({**ALL_MET, "I1": "NO_EVIDENCE", "I3": "NO_EVIDENCE"}, "INSUFFICIENT_INFO")],
                   "PainPoints": [PAINS]})
    run = run_account(client, accounts["ACC-5"], product)
    assert client.calls == ["FitScreen", "PainPoints"]
    assert run.email is None
    assert run.next_action == "REQUEST_MORE_RESEARCH"
    assert [r.split(":")[0] for r in run.research_request] == ["I1", "I3"]


def test_fit_runs_full_workflow(fake, accounts, product):
    client = fake({"FitScreen": [fit_reply(ALL_MET, "FIT_OPEN_QUESTIONS")], "PainPoints": [PAINS],
                   "EmailDraft": [EMAIL], "LinkedInDrafts": [LINKEDIN], "ClaimCheck": [CLAIMS]})
    run = run_account(client, accounts["ACC-1"], product, tone="CONSULTATIVE")
    assert client.calls == ["FitScreen", "PainPoints", "EmailDraft", "LinkedInDrafts", "ClaimCheck"]
    assert run.gate.verdict == "FIT" and run.notes  # disagreement with the model is recorded
    assert run.failed_checks == []
    assert [c.label for c in run.claims] == ["SUPPORTED"]

    pending = build_row(run, {})
    assert pending["Next_Action"] == "PENDING_HUMAN_REVIEW" and pending["Reviewed_On"] == ""
    row = build_row(run, {"EMAIL": "APPROVE", "V1": "APPROVE", "V2": "EDIT", "V3": "REJECT"}, date(2026, 12, 19))
    assert row["Next_Action"] == "READY_FOR_REP_TO_SEND"
    assert row["LinkedIn_Variants_Approved"] == 2
    assert list(row) == FIELDS
    assert to_csv([row]).splitlines()[0].startswith("Account_ID,")


def test_salutations(accounts):
    contact = accounts["ACC-1"].contact
    assert salutation_for("FORMAL_BRIEF", contact) == "Dear Ms Shah,"
    assert salutation_for("DIRECT_PEER", contact) == "Hi Nandini,"


def test_evaluate_report(fake, accounts, product):
    from sales_outreach.evaluate import summarise

    client = fake({"FitScreen": [fit_reply({**ALL_MET, "I1": "FAILED"}, "NOT_A_FIT")]})
    run = run_account(client, accounts["ACC-4"], product)
    summary, md = summarise([run], "fake-model", "CONSULTATIVE")
    assert summary["gate_correct"] == 1
    assert "| ACC-4 | NOT_A_FIT | NOT_A_FIT |" in md
