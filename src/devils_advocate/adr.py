"""MADR / Nygard ADR.md importer and exporter for ASPIC+ DialecticalTrial.

Parses Markdown Architectural Decision Records (MADR / Nygard style) into
ASPIC+ DialecticalTrial arguments, and injects grounded verdicts back into
ADR.md decision sections so a trial's outcome is persisted alongside the
record it evaluated.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .engine import DialecticalTrial, evaluate_trial
from .models import ArgumentNode, InferenceRule, Premise


ADR_SECTION_ORDER = ("status", "context", "decision", "consequences", "verdict")


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-") or "adr"


@dataclass
class ADRRecord:
    """A parsed MADR / Nygard Architectural Decision Record."""

    title: str
    status: str = "proposed"
    context: str = ""
    decision: str = ""
    consequences: str = ""
    options: str = ""
    positive_consequences: str = ""
    negative_consequences: str = ""
    source_path: str = ""
    source_lineage: str = "adr"


def _split_adra_sections(text: str) -> tuple[str, dict[str, str]]:
    """Split ADR.md into ``(title, {heading_lower: body})``.

    Recognises the H1 title and any ``##``/``###`` section headings
    (case-insensitive), including the canonical MADR / Nygard sections
    Status, Context, Decision, and Consequences.
    """
    title = ""
    sections: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []

    def flush() -> None:
        nonlocal current_key, buf
        if current_key is not None:
            sections[current_key] = "\n".join(buf).strip()
        current_key = None
        buf = []

    for line in text.splitlines():
        h1 = re.match(r"^#\s+(?!#)(.+)$", line)
        if h1:
            flush()
            if not title:
                title = h1.group(1).strip()
            continue
        h2 = re.match(r"^##\s+(.+)$", line)
        if h2:
            flush()
            current_key = h2.group(1).strip().lower()
            continue
        h3 = re.match(r"^###\s+(.+)$", line)
        if h3:
            flush()
            current_key = h3.group(1).strip().lower()
            continue
        if current_key is not None:
            buf.append(line)
    flush()
    return title, sections


_PRIMARY_SECTION_KEYS = frozenset(
    {
        "consequences",
        "positive consequences",
        "negative consequences",
        "options",
        "status",
        "context",
        "context and problem statement",
        "decision",
        "decision outcome",
    }
)


def _first_section(sections: dict[str, str], *names: str) -> str:
    for name in names:
        body = sections.get(name, "")
        if body.strip():
            return body
    return ""


def _consequence_tail(text: str) -> str:
    stripped = re.sub(r"^(good|bad)\b[, ]*", "", text.strip(), count=1, flags=re.IGNORECASE)
    if stripped.lower().startswith("because"):
        stripped = stripped.split("because", 1)[1]
    return stripped.strip()


def _extract_pro_consequences(text: str) -> tuple[str, str]:
    """Return (positive, negative) from Positive/Negative or Good/Bad lines."""
    positive = ""
    negative = ""
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        low = s.lower()
        if low.startswith("positive:"):
            positive = positive or s.split(":", 1)[1].strip()
            continue
        if low.startswith("negative:"):
            negative = negative or s.split(":", 1)[1].strip()
            continue
        t = s.strip("-*").strip()
        if not positive and re.match(r"^good\b", t, re.IGNORECASE):
            positive = _consequence_tail(t)
        elif not negative and re.match(r"^bad\b", t, re.IGNORECASE):
            negative = _consequence_tail(t)
    return positive, negative


def parse_adr(text: str, source_path: str = "") -> ADRRecord:
    """Parse a MADR / Nygard ADR.md document into an :class:`ADRRecord`.

    Recognises the canonical Nygard/MADR headings (Status, Context, Decision,
    Consequences, Options, Positive/Negative Consequences) plus the standard
    MADR heading aliases (Context and Problem Statement, Decision Outcome,
    and Good/Bad consequence bullets).
    """
    title, sections = _split_adra_sections(text)
    lineage = _slugify(Path(source_path).stem) if source_path else _slugify(title)

    options = _first_section(sections, "options", "considered options")
    raw_consequences = _first_section(sections, "consequences")
    positive = _first_section(sections, "positive consequences")
    negative = _first_section(sections, "negative consequences")

    consequences = ""
    if raw_consequences:
        consequences = raw_consequences.strip()
        extracted_positive, extracted_negative = _extract_pro_consequences(raw_consequences)
        positive = positive or extracted_positive
        negative = negative or extracted_negative
    elif positive or negative:
        if positive and negative:
            consequences = f"Positive: {positive}\nNegative: {negative}"
        elif positive:
            consequences = f"Positive: {positive}"
        else:
            consequences = f"Negative: {negative}"

    if not positive or not negative:
        for key, body in sections.items():
            if key in _PRIMARY_SECTION_KEYS or not body.strip():
                continue
            extracted_positive, extracted_negative = _extract_pro_consequences(body)
            if extracted_positive and not positive:
                positive = extracted_positive
            if extracted_negative and not negative:
                negative = extracted_negative

    return ADRRecord(
        title=title or "Untitled ADR",
        status=_first_section(sections, "status") or "proposed",
        context=_first_section(sections, "context", "context and problem statement"),
        decision=_first_section(sections, "decision", "decision outcome"),
        consequences=consequences,
        options=options,
        positive_consequences=positive,
        negative_consequences=negative,
        source_path=source_path,
        source_lineage=lineage,
    )


def import_adr_file(path: str | Path, trial_id: str | None = None) -> DialecticalTrial:
    """Read an ADR.md file and convert it into a :class:`DialecticalTrial`."""
    adr = parse_adr(Path(path).read_text(encoding="utf-8"), str(path))
    return adr_to_trial(adr, trial_id=trial_id)


def adr_to_trial(adr: ADRRecord, trial_id: str | None = None) -> DialecticalTrial:
    """Convert an :class:`ADRRecord` into an ASPIC+ :class:`DialecticalTrial`.

    The ADR title becomes the trial proposition, the Decision section becomes
    a pro argument's claim, and the Context section becomes a jointly
    necessary premise. Status and Consequences are carried in the argument's
    notes so the original record is preserved verbatim.
    """
    trial_id = trial_id or f"adr-{_slugify(adr.title)}"
    trial = DialecticalTrial(trial_id=trial_id, proposition=adr.title)

    premises: list[Premise] = []
    if adr.context:
        premises.append(
            Premise(
                premise_id=f"{trial_id}-P1",
                statement=adr.context,
                status="hypothetical",
                source_lineage=adr.source_lineage,
            )
        )
    trial.add_argument(
        ArgumentNode(
            arg_id=f"{trial_id}-A1",
            claim=adr.decision or adr.title,
            stance="pro",
            premises=premises,
            rule=InferenceRule(
                rule_id=f"{trial_id}-R1",
                kind="defeasible",
                label=f"ADR Decision: {adr.title}",
                applicability_condition="ADR context holds",
            ),
            burden="proponent",
            source_lineage=adr.source_lineage,
            notes=(
                f"Status: {adr.status}\n"
                f"Options: {adr.options}\n"
                f"Positive Consequences: {adr.positive_consequences}\n"
                f"Negative Consequences: {adr.negative_consequences}\n"
                f"Source: {adr.source_path}"
            ).strip(),
        )
    )
    return trial


def adr_verdict_section(trial: DialecticalTrial, verdict: Any) -> str:
    """Render a grounded verdict as an ADR.md ``## Verdict`` section."""
    status = "undecided"
    if verdict.grounded_in and not verdict.grounded_out:
        status = "accepted"
    elif verdict.grounded_out and not verdict.grounded_in:
        status = "rejected"

    return "\n".join(
        [
            "## Verdict (Devil's Advocate)",
            "",
            f"- **Proposition:** {trial.proposition}",
            f"- **Trial:** {trial.trial_id}",
            f"- **Grounded IN:** {', '.join(verdict.grounded_in) or 'none'}",
            f"- **Grounded OUT:** {', '.join(verdict.grounded_out) or 'none'}",
            f"- **Grounded UNDECIDED:** {', '.join(verdict.grounded_undecided) or 'none'}",
            f"- **Status:** {status}",
            "",
            f"*{verdict.summary}*",
            "",
        ]
    )


def render_adr(title: str, sections: dict[str, str]) -> str:
    """Re-render an ADR.md document from title and sections."""
    blocks = [f"# {title}"]
    for key in ADR_SECTION_ORDER:
        if key in sections:
            if key == "verdict":
                blocks.append(sections[key])
            else:
                blocks.append(f"## {key.capitalize()}")
                blocks.append(sections[key])
    for key, body in sections.items():
        if key not in ADR_SECTION_ORDER:
            blocks.append(f"## {key.capitalize()}")
            blocks.append(body)
    return "\n\n".join(blocks) + "\n"


def export_verdict_to_adr(
    path: str | Path,
    trial: DialecticalTrial,
    verdict: Any,
    dry_run: bool = False,
) -> str:
    """Inject the grounded verdict into an ADR.md decision section.

    Reads the ADR at ``path``, adds/replaces a ``## Verdict`` section derived
    from ``trial`` and ``verdict``, and writes the result back to ``path``
    (unless ``dry_run``). Returns the new document content.
    """
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    title, sections = _split_adra_sections(text)
    # Remove any pre-existing verdict variants so the new section replaces them.
    sections = {k: v for k, v in sections.items() if not k.startswith("verdict")}
    sections["verdict"] = adr_verdict_section(trial, verdict)
    content = render_adr(title, sections)
    if not dry_run:
        path.write_text(content, encoding="utf-8")
    return content
