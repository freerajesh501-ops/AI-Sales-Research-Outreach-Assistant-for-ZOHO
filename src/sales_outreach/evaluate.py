"""Run every sample account through the workflow and write a report.

    python -m sales_outreach.evaluate            # all accounts, CONSULTATIVE tone
    python -m sales_outreach.evaluate --tone DIRECT_PEER --only ACC-1 ACC-2
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime

from .accounts import load_accounts, load_product_sheet
from .config import RESULTS_DIR, TONES
from .pipeline import AccountRun, run_account


def summarise(runs: list[AccountRun], model: str, tone: str) -> tuple[dict, str]:
    rows, labels = [], Counter()
    for r in runs:
        for c in r.claims:
            labels[c.label] += 1
        rows.append({
            "account": r.account.id,
            "expected": r.account.expected_verdict,
            "verdict": r.gate.verdict if r.gate else None,
            "model_verdict": r.gate.model_verdict if r.gate else None,
            "gate_correct": bool(r.gate and r.gate.verdict == r.account.expected_verdict),
            "drafted": r.email is not None,
            "failed_checks": [f"{c.name}: {c.detail}" for c in r.failed_checks],
            "flagged_claims": [f"{c.claim.draft} '{c.claim.exact_words}' -> {c.label} ({c.note})" for c in r.flagged_claims],
            "claims": len(r.claims),
            "next_action": r.next_action,
            "model_calls": r.model_calls,
        })

    correct = sum(x["gate_correct"] for x in rows)
    agree = sum(x["verdict"] == x["model_verdict"] for x in rows)
    summary = {
        "model": model, "tone": tone, "run_at": datetime.now().isoformat(timespec="seconds"),
        "accounts": len(rows), "gate_correct": correct, "model_agreed_with_rules": agree,
        "claim_labels": dict(labels), "model_calls": sum(x["model_calls"] for x in rows), "rows": rows,
    }

    md = [f"# Workflow report: {model}\n", f"Tone: {tone} · Run at: {summary['run_at']}\n",
          f"- Gate verdict matches the expected verdict: **{correct} of {len(rows)}**",
          f"- Model's own verdict agreed with the rules: **{agree} of {len(rows)}**",
          f"- Claims checked: **{sum(labels.values())}** ({', '.join(f'{k} {v}' for k, v in sorted(labels.items())) or 'none'})",
          f"- Model calls: **{summary['model_calls']}**\n",
          "| Account | Expected | Gate | Model said | Drafted | Failed checks | Flagged claims | Next action |",
          "|---|---|---|---|---|---|---|---|"]
    for x in rows:
        md.append(f"| {x['account']} | {x['expected']} | {x['verdict']} | {x['model_verdict']} | "
                  f"{'yes' if x['drafted'] else 'no'} | {len(x['failed_checks'])} | {len(x['flagged_claims'])} | {x['next_action']} |")
    details = [x for x in rows if x["failed_checks"] or x["flagged_claims"]]
    if details:
        md.append("\n## What the checks caught\n")
        for x in details:
            md.append(f"**{x['account']}**")
            md += [f"- Check failed: {f}" for f in x["failed_checks"]]
            md += [f"- Claim flagged: {f}" for f in x["flagged_claims"]]
            md.append("")
    return summary, "\n".join(md) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tone", default="CONSULTATIVE", choices=list(TONES))
    parser.add_argument("--only", nargs="*", help="Account IDs to run")
    parser.add_argument("--model", default=None)
    args = parser.parse_args(argv)

    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    from .llm import GeminiClient

    client = GeminiClient(model=args.model) if args.model else GeminiClient()
    product = load_product_sheet()
    accounts = [a for a in load_accounts() if not args.only or a.id in args.only]

    runs = []
    for a in accounts:
        print(f"{a.id} {a.name}", file=sys.stderr)
        runs.append(run_account(client, a, product, args.tone, progress=lambda s: print(f"  - {s}", file=sys.stderr)))

    summary, md = summarise(runs, client.model_name, args.tone)
    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (RESULTS_DIR / f"run-{stamp}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (RESULTS_DIR / f"report-{stamp}.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
