"""Streamlit demo: run an account through the workflow, review the drafts, save the CRM row.

Run:  streamlit run app.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).parent / "src"))

from sales_outreach.accounts import Account, Source, load_accounts, load_product_sheet  # noqa: E402
from sales_outreach.checks import check_email, check_linkedin  # noqa: E402
from sales_outreach.config import DEFAULT_MODEL, ICP, TONES  # noqa: E402
from sales_outreach.crm import build_row, to_csv  # noqa: E402
from sales_outreach.pipeline import default_alt_tone, run_account, salutation_for  # noqa: E402
from sales_outreach.schemas import EmailDraft, LinkedInVariant  # noqa: E402

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

st.set_page_config(page_title="AI Sales Research & Outreach Assistant", page_icon="📇", layout="wide")

VERDICT_COLOURS = {"FIT": "green", "FIT_OPEN_QUESTIONS": "orange", "INSUFFICIENT_INFO": "orange", "NOT_A_FIT": "red"}
LABEL_ICONS = {"SUPPORTED": "✅", "OUTDATED": "🕰️", "CONFLICTING": "⚠️", "UNSUPPORTED": "❌"}


@st.cache_data
def sample_data():
    return load_accounts(), load_product_sheet()


accounts, product = sample_data()
st.session_state.setdefault("runs", {})
st.session_state.setdefault("crm", {})

with st.sidebar:
    st.header("Settings")
    server_key = os.getenv("GEMINI_API_KEY", "")
    if not server_key:
        try:
            server_key = st.secrets.get("GEMINI_API_KEY", "")
        except Exception:
            server_key = ""
    user_key = st.text_input(
        "Gemini API key" + (" (optional)" if server_key else ""), type="password",
        help="Get a free key at aistudio.google.com/apikey. It stays in this browser session only."
             + (" Leave empty to use the demo key." if server_key else ""))
    key = user_key or server_key  # the server key never reaches the browser
    model = st.text_input("Model", value=DEFAULT_MODEL)
    tone = st.selectbox("Tone setting", list(TONES), format_func=lambda t: f"{t} · {TONES[t]['label']}")
    alt_tone = st.selectbox("Alternative tone (LinkedIn V3)", [t for t in TONES if t != tone],
                            index=[t for t in TONES if t != tone].index(default_alt_tone(tone)))
    st.divider()
    st.caption("**ICP**\n\n" + "\n\n".join(f"**{k}** {v}" for k, v in ICP.items()))

st.title("📇 AI Sales Research & Outreach Assistant")
st.caption("Fit screen → pain points → drafts → source check → human review → CRM. "
           "Sample data only. Not affiliated with or endorsed by Zoho.")

run_tab, crm_tab, how_tab = st.tabs(["Run an account", "CRM log", "How it works"])


def parse_custom(name: str, city: str, sector: str, contact_name: str, first: str, role: str, raw: str) -> Account:
    sources = []
    for i, line in enumerate([ln for ln in raw.splitlines() if ln.strip()], 1):
        parts = [p.strip() for p in line.split("|", 2)]
        if len(parts) == 3:
            kind, when, text = parts
        else:
            kind, when, text = "Source", "", line.strip()
        sources.append(Source(id=f"NEW-1-S{i}", type=kind or "Source", date=when or None, text=text))
    return Account(id="NEW-1", name=name or "New account", city=city, sector=sector, website="",
                   contact={"name": contact_name or "NOT_SUPPLIED", "first_name": first or contact_name or "NOT_SUPPLIED",
                            "role": role or "NOT_SUPPLIED"},
                   sources=sources)


def checks_table(checks) -> None:
    st.dataframe([{"": "✅" if c.passed else "❌", "Check": c.name, "Result": c.detail} for c in checks],
                 hide_index=True, use_container_width=True)


with run_tab:
    options = [a.id for a in accounts] + ["NEW"]
    choice = st.selectbox(
        "Account", options,
        format_func=lambda i: "➕ Paste your own sources" if i == "NEW"
        else next(f"{a.id} · {a.name} ({a.city})" for a in accounts if a.id == i))

    if choice == "NEW":
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Company name")
        city = c2.text_input("City")
        sector = c3.text_input("Sector")
        c4, c5, c6 = st.columns(3)
        contact_name = c4.text_input("Contact name with title", placeholder="Ms Asha Rao")
        first = c5.text_input("Contact first name", placeholder="Asha")
        role = c6.text_input("Contact role", placeholder="Head of Sales")
        raw = st.text_area("Sources, one per line:  type | date (YYYY-MM-DD or blank) | text", height=160,
                           placeholder="Company website | | We make ... in Pune.\nNews article | 2026-10-01 | The company employs about 300 people ...")
        account = parse_custom(name, city, sector, contact_name, first, role, raw)
    else:
        account = next(a for a in accounts if a.id == choice)
        with st.expander(f"Sources for {account.name} ({len(account.sources)})"):
            for s in account.sources:
                st.markdown(f"**[{s.id}]** {s.type} · *{s.date or 'undated'}*  \n{s.text}")

    if st.button("Run workflow", type="primary", disabled=not account.sources):
        if not key:
            st.error("Add your Gemini API key in the sidebar first.")
        else:
            from sales_outreach.llm import GeminiClient

            try:
                client = GeminiClient(api_key=key, model=model)
                with st.status("Running the workflow...", expanded=True) as status:
                    run = run_account(client, account, product, tone, alt_tone, progress=st.write)
                    status.update(label=f"Done: {run.model_calls} model calls", state="complete")
                st.session_state.runs[account.id] = run
                st.session_state.pop(f"review-{account.id}", None)
            except Exception as exc:  # show the API error instead of a stack trace
                st.error(f"The model call failed: {exc}")

    run = st.session_state.runs.get(account.id)
    if run:
        st.subheader("1 · Fit screen")
        v = run.gate.verdict
        st.markdown(f"Verdict: :{VERDICT_COLOURS[v]}[**{v}**] · rule: {run.gate.rule} · next: `{run.next_action}`")
        for note in run.notes:
            st.info(note)
        st.write(run.fit.summary)
        st.dataframe([{"Criterion": f"{c.criterion} {ICP[c.criterion]}", "Status": c.status, "Evidence": c.evidence,
                       "Sources": ", ".join(c.source_ids)} for c in run.fit.criteria],
                     hide_index=True, use_container_width=True)
        if run.fit.superseded_sources:
            st.caption("Outdated facts: " + "; ".join(run.fit.superseded_sources))
        if run.research_request:
            st.warning("**Research request**\n\n" + "\n".join(f"- {r}" for r in run.research_request))

        if run.pain_points:
            st.subheader("2 · Pain points")
            st.dataframe([{"Pain point": p.statement, "Confidence": p.confidence, "Sources": ", ".join(p.source_ids),
                           "Why": p.reasoning} for p in run.pain_points.pain_points],
                         hide_index=True, use_container_width=True)
            if run.pain_points.insufficient_evidence:
                st.caption("Insufficient evidence: " + "; ".join(run.pain_points.insufficient_evidence))

        if run.email:
            st.subheader("3 · Drafts and checks")
            st.caption(f"Main tone {run.tone}, V3 in {run.alt_tone}. Every limit is recounted in code; "
                       "the model's own counts are not used.")
            e_col, l_col = st.columns(2)
            with e_col:
                st.markdown(f"**Email** · Subject: *{run.email.subject}*")
                st.text(run.email.body)
                checks_table(run.email_checks)
            with l_col:
                for label, variant in (("V1", run.linkedin.v1_connection_note), ("V2", run.linkedin.v2_follow_up),
                                       ("V3", run.linkedin.v3_alt_tone_note)):
                    st.markdown(f"**LinkedIn {label}**")
                    st.text(variant.text)
                    with st.expander(f"{label} checks"):
                        checks_table(run.linkedin_checks[label])

            st.subheader("4 · Claim ledger")
            st.caption("Each quote is matched against the real source text. A quote that is not there, or an anonymous "
                       "source, makes the claim UNSUPPORTED whatever the model said.")
            st.dataframe([{"": LABEL_ICONS[c.label], "Draft": c.claim.draft, "Claim": c.claim.exact_words,
                           "Source": c.claim.source_id, "Quote": c.claim.quote, "Label": c.label, "Note": c.note}
                          for c in run.claims], hide_index=True, use_container_width=True)

            st.subheader("5 · Human review")
            st.caption("Nothing is sent from this app. A draft with a failed check or a flagged claim cannot be "
                       "approved as written: edit it so the checks pass, or reject it.")
            salutation = salutation_for(run.tone, run.account.contact)
            flagged = {c.claim.draft.upper(): [] for c in run.flagged_claims}
            for c in run.flagged_claims:
                flagged[c.claim.draft.upper()].append(c.claim.exact_words)

            decisions, ready = {}, True
            items = [("EMAIL", run.email_checks), ("V1", run.linkedin_checks["V1"]),
                     ("V2", run.linkedin_checks["V2"]), ("V3", run.linkedin_checks["V3"])]
            cols = st.columns(4)
            for (label, checks), col in zip(items, cols):
                with col:
                    problems = [c for c in checks if not c.passed]
                    blocked = bool(problems or flagged.get(label))
                    allowed = ["EDIT", "REJECT"] if blocked else ["APPROVE", "EDIT", "REJECT"]
                    decision = st.selectbox(label, ["—"] + allowed, key=f"dec-{account.id}-{label}")
                    if blocked:
                        st.caption("Needs an edit: " + "; ".join(
                            [c.name for c in problems] + [f"flagged claim '{w}'" for w in flagged.get(label, [])]))
                    if decision == "EDIT":
                        if label == "EMAIL":
                            subj = st.text_input("Subject", run.email.subject, key=f"subj-{account.id}")
                            text = st.text_area("Edited email", run.email.body, height=260, key=f"edit-{account.id}-{label}")
                            new_checks = check_email(EmailDraft(subject=subj, body=text, facts_used=[]),
                                                     run.tone, salutation, run.account, product)
                        else:
                            original = {"V1": run.linkedin.v1_connection_note, "V2": run.linkedin.v2_follow_up,
                                        "V3": run.linkedin.v3_alt_tone_note}[label]
                            text = st.text_area(f"Edited {label}", original.text, height=160, key=f"edit-{account.id}-{label}")
                            field = {"V1": "v1_connection_note", "V2": "v2_follow_up", "V3": "v3_alt_tone_note"}[label]
                            edited = run.linkedin.model_copy(update={field: LinkedInVariant(text=text, facts_used=[])})
                            new_checks = check_linkedin(edited, run.tone, run.account, product)[label]
                        still_flagged = [w for w in flagged.get(label, []) if w and w.lower() in text.lower()]
                        bad = [c.name for c in new_checks if not c.passed] + [f"'{w}' still present" for w in still_flagged]
                        if bad:
                            st.error("Still failing: " + "; ".join(bad))
                            ready = False
                        else:
                            st.success("Edited version passes")
                    if decision == "—":
                        ready = False
                    else:
                        decisions[label] = decision

            if st.button("Save review to CRM log", disabled=not ready,
                         help="Choose a decision for all four drafts; edits must pass their checks."):
                st.session_state.crm[account.id] = build_row(run, decisions)
                st.success("Saved. See the CRM log tab.")
        elif st.button("Save to CRM log"):
            st.session_state.crm[account.id] = build_row(run, {})
            st.success("Saved. See the CRM log tab.")

with crm_tab:
    rows = list(st.session_state.crm.values())
    if not rows:
        st.info("Run an account and save it to see the CRM-ready rows here.")
    else:
        st.dataframe(rows, hide_index=True, use_container_width=True)
        st.download_button("Download CSV", to_csv(rows), "crm_log.csv", "text/csv")

with how_tab:
    st.markdown("""
**The fit gate decides, not the model.** The model reports each ICP criterion with its evidence; fixed rules in code
turn that into the verdict. NOT_A_FIT stops at once. INSUFFICIENT_INFO gets pain points and a research request but
no drafts.

**Every claim needs a quote.** The claim check must copy a quote from the source it cites. The app looks for that
quote in the real source text; if it is not there, or the source is anonymous, the claim is UNSUPPORTED.

**Counts are recounted.** Subject words, body words, characters and prospect facts are counted in code against the
tone's limits, together with banned phrases, hedging words, emoji and source IDs that do not exist.

**People approve.** A draft with a problem cannot be approved as written. Nothing is ever sent from the app; the
saved CRM row tells the rep what is ready.
""")
