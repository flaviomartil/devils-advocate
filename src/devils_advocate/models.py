"""Core data models for ASPIC+ structured argumentation and Dung semantics."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

RuleKind = Literal["strict", "defeasible"]
AttackKind = Literal["rebuttal", "undermine", "undercut"]
BurdenOfProof = Literal["proponent", "opponent", "shared"]
EpistemicStatus = Literal["evidenced", "hypothetical"]
DungLabel = Literal["IN", "OUT", "UNDECIDED"]


@dataclass(frozen=True)
class EvidenceReceipt:
    """Verifiable evidence receipt grounding a premise or rule."""

    receipt_id: str
    source_uri: str
    summary: str
    strength: float  # 0.0 to 1.0
    sha256: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Premise:
    """Explicit premise inside a jointly-necessary hyperedge."""

    premise_id: str
    statement: str
    status: EpistemicStatus = "hypothetical"
    evidence_ids: tuple[str, ...] = ()
    source_lineage: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "premise_id": self.premise_id,
            "statement": self.statement,
            "status": self.status,
            "evidence_ids": list(self.evidence_ids),
            "source_lineage": self.source_lineage,
        }


@dataclass(frozen=True)
class InferenceRule:
    """ASPIC+ inference step (strict -> or defeasible =>)."""

    rule_id: str
    kind: RuleKind
    label: str
    applicability_condition: str = "normal_operating_assumptions"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ArgumentNode:
    """Structured ASPIC+ argument with premise hyperedge and rule."""

    arg_id: str
    claim: str
    stance: Literal["pro", "con", "neutral"]
    premises: list[Premise]
    rule: InferenceRule
    burden: BurdenOfProof = "proponent"
    source_lineage: str = ""
    notes: str = ""

    @property
    def is_grounded_in_evidence(self) -> bool:
        return bool(self.premises) and all(p.status == "evidenced" for p in self.premises)

    @property
    def hypothetical_premises(self) -> list[Premise]:
        return [p for p in self.premises if p.status == "hypothetical"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "arg_id": self.arg_id,
            "claim": self.claim,
            "stance": self.stance,
            "premises": [p.to_dict() for p in self.premises],
            "rule": self.rule.to_dict(),
            "burden": self.burden,
            "source_lineage": self.source_lineage,
            "is_grounded_in_evidence": self.is_grounded_in_evidence,
            "notes": self.notes,
        }


@dataclass(frozen=True)
class AttackEdge:
    """Directed ASPIC+ attack edge between two arguments."""

    attack_id: str
    attacker_id: str
    target_id: str
    kind: AttackKind
    target_ref: str  # conclusion claim, premise_id, or rule_id
    rationale: str
    source_lineage: str = ""
    deduplicated_aliases: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "attack_id": self.attack_id,
            "attacker_id": self.attacker_id,
            "target_id": self.target_id,
            "kind": self.kind,
            "target_ref": self.target_ref,
            "rationale": self.rationale,
            "source_lineage": self.source_lineage,
            "deduplicated_aliases": list(self.deduplicated_aliases),
        }


@dataclass
class SensitivityItem:
    """Minimal missing evidence item capable of resolving an UNDECIDED cycle."""

    target_arg_id: str
    target_premise_id: str
    statement: str
    burden: BurdenOfProof
    impact_summary: str
    resolves_undecided: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DialecticalVerdict:
    """Complete Dung + ASPIC+ verdict with conditions and extensions."""

    trial_id: str
    proposition: str
    seed: int
    grounded_in: list[str]
    grounded_out: list[str]
    grounded_undecided: list[str]
    preferred_extensions: list[list[str]]
    stable_extensions: list[list[str]]
    labels: dict[str, DungLabel]
    missing_evidence: list[SensitivityItem]
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "trial_id": self.trial_id,
            "proposition": self.proposition,
            "seed": self.seed,
            "grounded_in": self.grounded_in,
            "grounded_out": self.grounded_out,
            "grounded_undecided": self.grounded_undecided,
            "preferred_extensions": self.preferred_extensions,
            "stable_extensions": self.stable_extensions,
            "labels": self.labels,
            "missing_evidence": [m.to_dict() for m in self.missing_evidence],
            "summary": self.summary,
        }
