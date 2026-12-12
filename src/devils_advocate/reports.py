"""Formatters for Terminal, JSON, JSON-LD, Markdown, and Dark-Mode HTML Dossier."""

from __future__ import annotations

import html
import json
from typing import Any

from .engine import DialecticalTrial, evaluate_trial
from .models import DialecticalVerdict
from .storage import to_jsonld


def _c(text: str, code: str, no_color: bool) -> str:
    if no_color:
        return text
    return f"\033[{code}m{text}\033[0m"


def render_text(
    trial: DialecticalTrial,
    verdict: DialecticalVerdict | None = None,
    *,
    no_color: bool = False,
    verbose: bool = False,
) -> str:
    if verdict is None:
        verdict = evaluate_trial(trial)
    _, defeat_evals = trial.compute_defeat_graph()
    lines: list[str] = []
    title = _c(f"THE DEVIL'S ADVOCATE // {trial.trial_id}", "1;35", no_color)
    lines.append(title)
    lines.append(_c(f"Proposition: {trial.proposition}", "1", no_color))
    lines.append("")

    label_styles = {"IN": "1;32", "OUT": "1;31", "UNDECIDED": "1;33"}
    lines.append(_c("ARGUMENTS & GROUNDED LABELS", "1;36", no_color))
    for aid in sorted(trial.arguments):
        arg = trial.arguments[aid]
        lbl = verdict.labels.get(aid, "UNDECIDED")
        badge = _c(f"[{lbl:9s}]", label_styles.get(lbl, "0"), no_color)
        grounding = "evidenced" if arg.is_grounded_in_evidence else "hypothetical"
        lines.append(f"  {badge} {aid} ({arg.stance}, {arg.rule.kind}, {grounding}): {arg.claim}")
        if verbose:
            for p in arg.premises:
                lines.append(f"      - Premise {p.premise_id} [{p.status}]: {p.statement}")
            lines.append(f"      - Rule {arg.rule.rule_id} ({arg.rule.kind}): {arg.rule.label}")

    lines.append("")
    lines.append(_c("OBJECTION GRAPH (ASPIC+ ATTACKS)", "1;36", no_color))
    for edge, ev in zip(trial.attacks, defeat_evals):
        status = _c("DEFEAT", "32", no_color) if ev["defeat"] else _c("BLOCKED", "33", no_color)
        alias_note = (
            f" (deduped {len(edge.deduplicated_aliases)} paraphrase(s))"
            if edge.deduplicated_aliases
            else ""
        )
        lines.append(
            f"  {edge.attack_id}: {edge.attacker_id} --[{edge.kind} -> {edge.target_ref}]--> "
            f"{edge.target_id} [{status}]{alias_note}"
        )
        if verbose:
            lines.append(f"      Rationale: {edge.rationale}")
            lines.append(f"      Policy: {ev['reason']}")

    lines.append("")
    lines.append(_c("DUNG SEMANTICS VERDICT", "1;36", no_color))
    lines.append(f"  Grounded IN:        {verdict.grounded_in}")
    lines.append(f"  Grounded OUT:       {verdict.grounded_out}")
    lines.append(f"  Grounded UNDECIDED: {verdict.grounded_undecided}")
    lines.append(f"  Preferred Ext(s):   {verdict.preferred_extensions}")
    lines.append(f"  Stable Ext(s):      {verdict.stable_extensions}")

    if verdict.missing_evidence:
        lines.append("")
        lines.append(_c("MINIMAL MISSING EVIDENCE TO BREAK TIES", "1;33", no_color))
        for item in verdict.missing_evidence:
            lines.append(
                f"  * {item.target_arg_id}.{item.target_premise_id} (burden: {item.burden}): "
                f"{item.statement}"
            )
            lines.append(f"    -> {item.impact_summary}")

    lines.append("")
    lines.append(_c(f"Verdict: {verdict.summary}", "1", no_color))
    return "\n".join(lines)


def render_markdown(trial: DialecticalTrial, verdict: DialecticalVerdict | None = None) -> str:
    if verdict is None:
        verdict = evaluate_trial(trial)
    _, defeat_evals = trial.compute_defeat_graph()
    out = [
        f"# Dialectical Dossier: `{trial.trial_id}`",
        "",
        f"**Proposition:** {trial.proposition}",
        "",
        "## Arguments",
        "",
        "| ID | Label | Stance | Rule | Grounded | Claim |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for aid in sorted(trial.arguments):
        arg = trial.arguments[aid]
        out.append(
            f"| `{aid}` | **{verdict.labels[aid]}** | {arg.stance} | `{arg.rule.kind}` | "
            f"{'yes' if arg.is_grounded_in_evidence else 'no'} | {arg.claim} |"
        )
    out.extend(
        [
            "",
            "## Objections",
            "",
            "| Attack | Edge | Kind | Target Ref | Result |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
    )
    for edge, ev in zip(trial.attacks, defeat_evals):
        out.append(
            f"| `{edge.attack_id}` | `{edge.attacker_id} -> {edge.target_id}` | "
            f"`{edge.kind}` | `{edge.target_ref}` | {'DEFEAT' if ev['defeat'] else 'BLOCKED'} |"
        )
    out.extend(
        [
            "",
            "## Extensions",
            "",
            f"- **Grounded IN:** `{verdict.grounded_in}`",
            f"- **Grounded OUT:** `{verdict.grounded_out}`",
            f"- **Grounded UNDECIDED:** `{verdict.grounded_undecided}`",
            f"- **Preferred Extensions:** `{verdict.preferred_extensions}`",
            f"- **Stable Extensions:** `{verdict.stable_extensions}`",
            "",
            f"**Summary:** {verdict.summary}",
        ]
    )
    return "\n".join(out)


def render_html_dossier(trial: DialecticalTrial, verdict: DialecticalVerdict | None = None) -> str:
    """Render dark-mode interactive HTML ASPIC+ Attack/Support & Extension Dossier."""
    if verdict is None:
        verdict = evaluate_trial(trial)
    payload = to_jsonld(trial, verdict)
    data_json = json.dumps(payload, ensure_ascii=True)
    esc_prop = html.escape(trial.proposition)
    esc_id = html.escape(trial.trial_id)
    esc_sum = html.escape(verdict.summary)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>The Devil's Advocate — {esc_id}</title>
<style>
  :root {{
    --bg: #0f1014;
    --panel: #171921;
    --panel-2: #1f222d;
    --border: #2c3140;
    --text: #eceef4;
    --muted: #9aa2b8;
    --burgundy: #9e2a3b;
    --gold: #d4a64a;
    --green: #38b87c;
    --red: #e05260;
    --amber: #e2a93b;
    --blue: #6aa4ff;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }}
  header {{
    padding: 24px 32px; border-bottom: 1px solid var(--border);
    background: linear-gradient(135deg, #16131a 0%, #171921 60%, #1d1814 100%);
  }}
  .eyebrow {{ color: var(--gold); font-size: 12px; letter-spacing: 0.14em; text-transform: uppercase; font-weight: 700; }}
  h1 {{ margin: 6px 0 8px; font-size: 24px; }}
  .prop {{ color: var(--muted); font-size: 15px; max-width: 900px; }}
  main {{ max-width: 1220px; margin: 0 auto; padding: 24px 32px 48px; display: grid; gap: 20px; }}
  .kpi-row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }}
  .kpi {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px;
  }}
  .kpi .num {{ font-size: 26px; font-weight: 700; margin-top: 4px; }}
  .kpi .lbl {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; }}
  .card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px;
  }}
  .card h2 {{ margin: 0 0 14px; font-size: 16px; color: var(--gold); letter-spacing: 0.03em; }}
  .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }}
  .tab {{
    background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
    padding: 6px 12px; border-radius: 999px; cursor: pointer; font-size: 13px;
  }}
  .tab.active {{ background: var(--burgundy); border-color: var(--gold); color: #fff; }}
  .grid-2 {{ display: grid; grid-template-columns: 1.2fr 1fr; gap: 20px; }}
  @media (max-width: 920px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
  .arg-card {{
    background: var(--panel-2); border: 1px solid var(--border); border-radius: 10px;
    padding: 12px 14px; margin-bottom: 10px;
  }}
  .arg-head {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; }}
  .badge {{
    font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px; text-transform: uppercase;
  }}
  .IN {{ background: rgba(56,184,124,0.18); color: var(--green); border: 1px solid rgba(56,184,124,0.4); }}
  .OUT {{ background: rgba(224,82,96,0.18); color: var(--red); border: 1px solid rgba(224,82,96,0.4); }}
  .UNDECIDED {{ background: rgba(226,169,59,0.18); color: var(--amber); border: 1px solid rgba(226,169,59,0.4); }}
  .meta {{ font-size: 12px; color: var(--muted); }}
  .prem {{ font-size: 13px; margin: 4px 0 0 12px; color: #d5d9e4; }}
  .ev-tag {{ color: var(--green); font-weight: 600; }}
  .hyp-tag {{ color: var(--amber); font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; font-size: 12px; text-transform: uppercase; }}
  .defeat-yes {{ color: var(--green); font-weight: 700; }}
  .defeat-no {{ color: var(--amber); font-weight: 700; }}
  .summary-box {{
    border-left: 4px solid var(--gold); background: var(--panel-2); padding: 12px 16px; border-radius: 6px;
  }}
</style>
</head>
<body>
<header>
  <div class="eyebrow">The Devil's Advocate // ASPIC+ &amp; Dung Dialectical Dossier</div>
  <h1>{esc_id}</h1>
  <div class="prop">{esc_prop}</div>
</header>
<main>
  <div class="summary-box">{esc_sum}</div>
  <div class="kpi-row" id="kpis"></div>
  <div class="card">
    <h2>Extension Semantics Explorer</h2>
    <div class="tabs" id="ext-tabs"></div>
    <div id="ext-detail" class="meta"></div>
  </div>
  <div class="grid-2">
    <div class="card">
      <h2>Structured ASPIC+ Arguments</h2>
      <div id="arg-list"></div>
    </div>
    <div class="card">
      <h2>Objection Graph &amp; Defeat Resolution</h2>
      <table>
        <thead><tr><th>ID</th><th>Edge</th><th>Kind</th><th>Status</th></tr></thead>
        <tbody id="atk-body"></tbody>
      </table>
      <h2 style="margin-top:20px;">Minimal Missing Evidence</h2>
      <div id="sens-list"></div>
    </div>
  </div>
</main>
<script>
const DOSSIER = {data_json};
const v = DOSSIER.verdict;
const kpis = [
  ["Arguments", DOSSIER.arguments.length, "var(--text)"],
  ["Grounded IN", v.groundedExtension.length, "var(--green)"],
  ["Grounded OUT", v.groundedOut.length, "var(--red)"],
  ["UNDECIDED", v.groundedUndecided.length, "var(--amber)"],
  ["Preferred Exts", v.preferredExtensions.length, "var(--blue)"],
];
document.getElementById("kpis").innerHTML = kpis.map(([l, n, c]) =>
  `<div class="kpi"><div class="lbl">${{l}}</div><div class="num" style="color:${{c}}">${{n}}</div></div>`
).join("");

const modes = [
  {{ name: "Grounded (Skeptical)", set: v.groundedExtension }},
  ...v.preferredExtensions.map((ext, i) => ({{ name: `Preferred #${{i+1}}`, set: ext }})),
  ...v.stableExtensions.map((ext, i) => ({{ name: `Stable #${{i+1}}`, set: ext }})),
];
let activeIdx = 0;
function renderTabs() {{
  const tabsEl = document.getElementById("ext-tabs");
  tabsEl.innerHTML = modes.map((m, i) =>
    `<button class="tab ${{i===activeIdx ? 'active' : ''}}" onclick="selectExt(${{i}})">${{m.name}}</button>`
  ).join("");
  const cur = modes[activeIdx];
  document.getElementById("ext-detail").innerHTML =
    `Accepted set: <strong>[${{cur.set.join(", ") || "empty"}}]</strong>`;
  renderArgs(new Set(cur.set));
}}
window.selectExt = (i) => {{ activeIdx = i; renderTabs(); }};

function renderArgs(activeSet) {{
  document.getElementById("arg-list").innerHTML = DOSSIER.arguments.map(a => {{
    const lbl = activeIdx === 0 ? v.labels[a.arg_id] : (activeSet.has(a.arg_id) ? "IN" : "OUT");
    const prems = a.premises.map(p =>
      `<div class="prem">&bull; <strong>${{p.premise_id}}</strong> [<span class="${{p.status==='evidenced'?'ev-tag':'hyp-tag'}}">${{p.status}}</span>]: ${{p.statement}}</div>`
    ).join("");
    return `<div class="arg-card">
      <div class="arg-head">
        <strong>${{a.arg_id}} &middot; ${{a.stance.toUpperCase()}} (${{a.rule.kind}})</strong>
        <span class="badge ${{lbl}}">${{lbl}}</span>
      </div>
      <div>${{a.claim}}</div>
      ${{prems}}
      <div class="meta" style="margin-top:6px;">Rule ${{a.rule.rule_id}}: ${{a.rule.label}} &middot; Burden: ${{a.burden}}</div>
    </div>`;
  }}).join("");
}}

document.getElementById("atk-body").innerHTML = DOSSIER.attacks.map(a => {{
  const ev = a.evaluation;
  return `<tr>
    <td><strong>${{a.attack_id}}</strong></td>
    <td>${{a.attacker_id}} &rarr; ${{a.target_id}}<div class="meta">${{a.rationale}}</div></td>
    <td>${{a.kind}}</td>
    <td class="${{ev.defeat ? 'defeat-yes' : 'defeat-no'}}">${{ev.defeat ? 'DEFEAT' : 'BLOCKED'}}</td>
  </tr>`;
}}).join("");

document.getElementById("sens-list").innerHTML = v.missingEvidence.length
  ? v.missingEvidence.map(m =>
      `<div class="arg-card"><strong>${{m.target_arg_id}}.${{m.target_premise_id}}</strong> (burden: ${{m.burden}})<div class="meta">${{m.statement}}</div><div style="font-size:12px;margin-top:4px;color:var(--gold)">${{m.impact_summary}}</div></div>`
    ).join("")
  : `<div class="meta">No unresolved UNDECIDED cycles.</div>`;

renderTabs();
</script>
</body>
</html>
"""


def format_output(
    trial: DialecticalTrial,
    fmt: str,
    verdict: DialecticalVerdict | None = None,
    *,
    no_color: bool = False,
    verbose: bool = False,
) -> str:
    if verdict is None:
        verdict = evaluate_trial(trial)
    if fmt == "text":
        return render_text(trial, verdict, no_color=no_color, verbose=verbose)
    if fmt == "json":
        return json.dumps(
            {"trial": trial.to_dict(), "verdict": verdict.to_dict()},
            indent=2,
            ensure_ascii=True,
        )
    if fmt == "jsonld":
        return json.dumps(to_jsonld(trial, verdict), indent=2, ensure_ascii=True)
    if fmt == "markdown":
        return render_markdown(trial, verdict)
    if fmt == "html":
        return render_html_dossier(trial, verdict)
    raise ValueError(f"Unsupported format: {fmt}")
