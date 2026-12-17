"""Reports: terminal, Markdown, JSON, JUnit (CI), self-contained HTML."""
from __future__ import annotations

import html
import json
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from .campaign import CampaignReport


def campaign_to_dict(report: CampaignReport) -> dict[str, Any]:
    rel = report.reliability
    lo, hi = rel.ci()
    return {
        "campaign": report.name,
        "trials": rel.trials, "passes": rel.passes,
        "pass_at_1": round(rel.pass_at_1, 4),
        "pass_hat_8": round(rel.pass_hat_k(8), 4),
        "ci95": [round(lo, 4), round(hi, 4)],
        "duplicate_rate": round(report.duplicate_rate, 4),
        "false_success_rate": round(report.false_success_rate, 4),
        "discarded": len(report.outcomes) - len(report.counted),
        "by_fault": {k: {"passes": v.passes, "trials": v.trials}
                     for k, v in report.by_fault().items()},
        "failures": [{"fault": o.fault, "seed": o.seed,
                      "summary": o.grade.summary()}
                     for o in report.counted if not o.grade.passed],
    }


def campaign_markdown(report: CampaignReport) -> str:
    d = campaign_to_dict(report)
    lines = [f"# OnceGuard campaign: {d['campaign']}", "",
             f"- pass^1: **{d['pass_at_1']:.1%}** "
             f"(95% CI {d['ci95'][0]:.1%}-{d['ci95'][1]:.1%}, n={d['trials']})",
             f"- pass^8: **{d['pass_hat_8']:.1%}**",
             f"- duplicate-effect rate: **{d['duplicate_rate']:.1%}**",
             f"- false-success rate: **{d['false_success_rate']:.1%}**", "",
             "| fault | pass | trials |", "|---|---:|---:|"]
    for fault, v in d["by_fault"].items():
        lines.append(f"| {fault} | {v['passes']} | {v['trials']} |")
    if d["failures"]:
        lines += ["", "## Failures", ""]
        lines += [f"- `{f['fault']}` seed {f['seed']}: {f['summary']}"
                  for f in d["failures"]]
    return "\n".join(lines) + "\n"


def campaign_junit(report: CampaignReport) -> str:
    cases = []
    for o in report.counted:
        name = xml_escape(f"{o.fault}[seed={o.seed}]")
        if o.grade.passed:
            cases.append(f'  <testcase classname="onceguard" name="{name}"/>')
        else:
            cases.append(
                f'  <testcase classname="onceguard" name="{name}">'
                f'<failure message="{xml_escape(o.grade.summary())}"/></testcase>')
    failures = sum(1 for o in report.counted if not o.grade.passed)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<testsuite name="onceguard:{xml_escape(report.name)}" '
            f'tests="{len(report.counted)}" failures="{failures}">\n'
            + "\n".join(cases) + "\n</testsuite>\n")


def campaign_html(report: CampaignReport) -> str:
    d = campaign_to_dict(report)
    rows = "".join(
        f"<tr><td>{html.escape(k)}</td><td>{v['passes']}/{v['trials']}</td></tr>"
        for k, v in d["by_fault"].items())
    fails = "".join(
        f"<li><code>{html.escape(f['fault'])}</code> seed {f['seed']}: "
        f"{html.escape(f['summary'])}</li>" for f in d["failures"]) or "<li>none</li>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>OnceGuard: {html.escape(d['campaign'])}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;
padding:0 1rem;color:#111}}table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:.4rem .6rem;text-align:left}}
.big{{font-size:2rem;font-weight:700}}</style></head><body>
<h1>OnceGuard campaign: {html.escape(d['campaign'])}</h1>
<p class="big">pass^1 {d['pass_at_1']:.1%} &middot; pass^8 {d['pass_hat_8']:.1%}</p>
<p>duplicate-effect rate {d['duplicate_rate']:.1%} &middot;
false-success rate {d['false_success_rate']:.1%} &middot; n={d['trials']}</p>
<table><tr><th>fault</th><th>pass</th></tr>{rows}</table>
<h2>Failures</h2><ul>{fails}</ul>
<p><small>Graded against backend state, not agent claims. By Karan Chhunchha.</small></p>
</body></html>
"""


def write_report(report: CampaignReport, path: str) -> str:
    if path.endswith(".json"):
        text = json.dumps(campaign_to_dict(report), indent=2)
    elif path.endswith(".md"):
        text = campaign_markdown(report)
    elif path.endswith(".xml"):
        text = campaign_junit(report)
    elif path.endswith(".html"):
        text = campaign_html(report)
    else:
        text = report.summary()
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path
