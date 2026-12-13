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

    Recognises the H1 title and any ``## Section`` headings (case-insensitive),
    including the canonical MADR / Nygard sections Status, Context, Decision,
    and Consequences.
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
        if current_key is not None:
            buf.append(line)
    flush()
    return title, sections


def parse_adr(text: str, source_path: str = "") -> ADRRecord:
    """Parse a MADR / Nygard ADR.md document into an :class:`ADRRecord`."""
    title, sections = _split_adra_sections(text)
    lineage = _slugify(Path(source_path).stem) if source_path else _slugify(title)

    options = sections.get("options", "") or sections.get("considered options", "")
    raw_consequences = sections.get("consequences", "")
    positive = sections.get("positive consequences", "").strip()
    negative = sections.get("negative consequences", "").strip()

    if raw_consequences:
        consequences = raw_consequences.strip()
        # Extract Positive/Negative from the combined consequences string
        # when separate sections are not present
        extracted_positive = ""
        extracted_negative = ""
        for line in consequences.splitlines():
            stripped = line.strip()
            if stripped.lower().startswith("positive:"):
                extracted_positive = stripped[len("positive:"):].strip()
            elif stripped.lower().startswith("negative:"):
                extracted_negative = stripped[len("negative:"):].strip()
        positive = positive or extracted_positive
        negative = negative or extracted_negative
        if not positive and not negative:
            consequences = raw_consequences.strip()
    elif positive and negative:
        consequences = f"Positive: {positive}\nNegative: {negative}"
    elif positive:
        consequences = f"Positive: {positive}"
    elif negative:
        consequences = f"Negative: {negative}"
    else:
        consequences = ""

    return ADRRecord(
        title=title or "Untitled ADR",
        status=sections.get("status", "proposed"),
        context=sections.get("context", ""),
        decision=sections.get("decision", ""),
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
