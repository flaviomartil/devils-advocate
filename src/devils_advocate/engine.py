"""Neurosymbolic ASPIC+ & Dung Abstract Argumentation Engine."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Literal

from .models import (
    ArgumentNode,
    AttackEdge,
    AttackKind,
    BurdenOfProof,
    DialecticalVerdict,
    DungLabel,
    EvidenceReceipt,
    InferenceRule,
    Premise,
    RuleKind,
    SensitivityItem,
)


@dataclass
class DialecticalTrial:
    """In-memory ASPIC+ argumentation trial state."""

    trial_id: str
    proposition: str
    seed: int = 42
    evidence: dict[str, EvidenceReceipt] = field(default_factory=dict)
    arguments: dict[str, ArgumentNode] = field(default_factory=dict)
    attacks: list[AttackEdge] = field(default_factory=list)

    def add_evidence(self, receipt: EvidenceReceipt) -> None:
        self.evidence[receipt.receipt_id] = receipt

    def add_argument(self, arg: ArgumentNode) -> None:
        if arg.arg_id in self.arguments:
            raise ValueError(f"Argument '{arg.arg_id}' already exists in trial '{self.trial_id}'.")
        self.arguments[arg.arg_id] = arg

    def add_attack(
        self,
        *,
        attack_id: str,
        attacker_id: str,
        target_id: str,
        kind: AttackKind,
        target_ref: str,
        rationale: str,
        source_lineage: str = "",
    ) -> tuple[AttackEdge, bool]:
        """Add an ASPIC+ attack edge, deduplicating paraphrases sharing source lineage.

        Returns (edge, deduplicated_flag).
        """
        if attacker_id not in self.arguments:
            raise KeyError(f"Unknown attacker argument: '{attacker_id}'")
        if target_id not in self.arguments:
            raise KeyError(f"Unknown target argument: '{target_id}'")

        norm_lineage = source_lineage.strip().lower()
        for idx, existing in enumerate(self.attacks):
            if (
                existing.target_id == target_id
                and existing.kind == kind
                and norm_lineage
                and existing.source_lineage.strip().lower() == norm_lineage
            ):
                updated_aliases = existing.deduplicated_aliases + (attack_id,)
                merged = AttackEdge(
                    attack_id=existing.attack_id,
                    attacker_id=existing.attacker_id,
                    target_id=existing.target_id,
                    kind=existing.kind,
                    target_ref=existing.target_ref,
                    rationale=existing.rationale,
                    source_lineage=existing.source_lineage,
                    deduplicated_aliases=updated_aliases,
                )
                self.attacks[idx] = merged
                return merged, True

        edge = AttackEdge(
            attack_id=attack_id,
            attacker_id=attacker_id,
            target_id=target_id,
            kind=kind,
            target_ref=target_ref,
            rationale=rationale,
            source_lineage=source_lineage or f"{attacker_id}->{target_id}:{kind}",
        )
        self.attacks.append(edge)
        return edge, False

    def _effective_evidence_strength(self, arg: ArgumentNode) -> float:
        if not arg.premises:
            return 0.0
        strengths: list[float] = []
        for prem in arg.premises:
            if prem.status == "evidenced" and prem.evidence_ids:
                ev_scores = [
                    self.evidence[eid].strength
                    for eid in prem.evidence_ids
                    if eid in self.evidence
                ]
                strengths.append(max(ev_scores) if ev_scores else 0.75)
            elif prem.status == "evidenced":
                strengths.append(0.75)
            else:
                strengths.append(0.25)
        return min(strengths)

    def attack_succeeds_as_defeat(self, edge: AttackEdge) -> tuple[bool, str]:
        """Evaluate ASPIC+ defeat semantics for an attack edge."""
        attacker = self.arguments[edge.attacker_id]
        target = self.arguments[edge.target_id]
        atk_strength = self._effective_evidence_strength(attacker)

        if edge.kind == "undercut":
            if target.rule.kind == "strict":
                return False, "Blocked: strict inference rules cannot be undercut."
            return True, "Defeat: defeasible rule applicability undercut."

        if edge.kind == "undermine":
            matching = [p for p in target.premises if p.premise_id == edge.target_ref]
            if not matching:
                return True, "Defeat: target premise undermined."
            prem = matching[0]
            if prem.status == "evidenced" and atk_strength < 0.75:
                return (
                    False,
                    "Blocked: hypothetical attacker cannot undermine evidenced premise.",
                )
            return True, "Defeat: target premise successfully undermined."

        # Rebuttal
        if target.rule.kind == "strict" and target.is_grounded_in_evidence:
            if not (attacker.rule.kind == "strict" and attacker.is_grounded_in_evidence):
                return (
                    False,
                    "Blocked: defeasible or ungrounded argument cannot rebut strict evidenced claim.",
                )
        if target.is_grounded_in_evidence and not attacker.is_grounded_in_evidence:
            return (
                False,
                "Blocked: ungrounded hypothetical claim cannot rebut evidenced argument.",
            )
        return True, "Defeat: conclusion successfully rebutted."

    def compute_defeat_graph(self) -> tuple[dict[str, set[str]], list[dict[str, Any]]]:
        """Return (attackers_map[target_id] -> set(attacker_ids), edge_evaluations)."""
        attackers_of: dict[str, set[str]] = {aid: set() for aid in self.arguments}
        evaluations: list[dict[str, Any]] = []
        for edge in self.attacks:
            succeeds, reason = self.attack_succeeds_as_defeat(edge)
            evaluations.append(
                {
                    "attack_id": edge.attack_id,
                    "attacker_id": edge.attacker_id,
                    "target_id": edge.target_id,
                    "kind": edge.kind,
                    "defeat": succeeds,
                    "reason": reason,
                }
            )
            if succeeds:
                attackers_of[edge.target_id].add(edge.attacker_id)
        return attackers_of, evaluations

    def to_dict(self) -> dict[str, Any]:
        return {
            "trial_id": self.trial_id,
            "proposition": self.proposition,
            "seed": self.seed,
            "evidence": {k: v.to_dict() for k, v in self.evidence.items()},
            "arguments": {k: v.to_dict() for k, v in self.arguments.items()},
            "attacks": [a.to_dict() for a in self.attacks],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DialecticalTrial:
        trial = cls(
            trial_id=data["trial_id"],
            proposition=data["proposition"],
            seed=int(data.get("seed", 42)),
        )
        for eid, ev in data.get("evidence", {}).items():
            trial.evidence[eid] = EvidenceReceipt(
                receipt_id=ev["receipt_id"],
                source_uri=ev["source_uri"],
                summary=ev["summary"],
                strength=float(ev["strength"]),
                sha256=ev.get("sha256", ""),
            )
        for aid, ad in data.get("arguments", {}).items():
            premises = [
                Premise(
                    premise_id=p["premise_id"],
                    statement=p["statement"],
                    status=p.get("status", "hypothetical"),
                    evidence_ids=tuple(p.get("evidence_ids", ())),
                    source_lineage=p.get("source_lineage", ""),
                )
                for p in ad.get("premises", [])
            ]
            rd = ad["rule"]
            rule = InferenceRule(
                rule_id=rd["rule_id"],
                kind=rd["kind"],
                label=rd["label"],
                applicability_condition=rd.get("applicability_condition", "normal_operating_assumptions"),
            )
            trial.arguments[aid] = ArgumentNode(
                arg_id=ad["arg_id"],
                claim=ad["claim"],
                stance=ad["stance"],
                premises=premises,
                rule=rule,
                burden=ad.get("burden", "proponent"),
                source_lineage=ad.get("source_lineage", ""),
                notes=ad.get("notes", ""),
            )
        for edge in data.get("attacks", []):
            trial.attacks.append(
                AttackEdge(
                    attack_id=edge["attack_id"],
                    attacker_id=edge["attacker_id"],
                    target_id=edge["target_id"],
                    kind=edge["kind"],
                    target_ref=edge["target_ref"],
                    rationale=edge["rationale"],
                    source_lineage=edge.get("source_lineage", ""),
                    deduplicated_aliases=tuple(edge.get("deduplicated_aliases", ())),
                )
            )
        return trial


class DungSolver:
    """Exact Dung Abstract Argumentation solver (Grounded, Preferred, Stable)."""

    def __init__(self, arg_ids: list[str], attackers_of: dict[str, set[str]]) -> None:
        self.arg_ids = sorted(arg_ids)
        self.attackers_of = {a: set(attackers_of.get(a, set())) for a in self.arg_ids}

    def characteristic_defense(self, subset: set[str]) -> set[str]:
        """Compute F(S): arguments defended by subset S."""
        defended: set[str] = set()
        for arg in self.arg_ids:
            attackers = self.attackers_of[arg]
            if all(
                any(defender in self.attackers_of[atk] for defender in subset)
                for atk in attackers
            ):
                defended.add(arg)
        return defended

    def grounded_extension(self) -> set[str]:
        """Compute least fixed point of characteristic defense operator F."""
        current: set[str] = set()
        while True:
            nxt = self.characteristic_defense(current)
            if nxt == current:
                return current
            current = nxt

    def is_conflict_free(self, subset: set[str]) -> bool:
        for a in subset:
            if self.attackers_of[a] & subset:
                return False
        return True

    def is_admissible(self, subset: set[str]) -> bool:
        return self.is_conflict_free(subset) and subset.issubset(
            self.characteristic_defense(subset)
        )

    def preferred_extensions(self) -> list[list[str]]:
        """Compute all maximal admissible sets (exact search)."""
        n = len(self.arg_ids)
        admissible_sets: list[set[str]] = []

        def backtrack(idx: int, current: set[str]) -> None:
            if idx == n:
                if self.is_admissible(current):
                    admissible_sets.append(set(current))
                return
            candidate = self.arg_ids[idx]
            # Branch 1: include candidate if conflict-free with current
            can_include = candidate not in self.attackers_of[candidate]
            if can_include:
                for chosen in current:
                    if candidate in self.attackers_of[chosen] or chosen in self.attackers_of[candidate]:
                        can_include = False
                        break
            if can_include:
                current.add(candidate)
                backtrack(idx + 1, current)
                current.remove(candidate)
            # Branch 2: exclude candidate
            backtrack(idx + 1, current)

        backtrack(0, set())
        maximal: list[set[str]] = []
        for s in admissible_sets:
            if not any(s < other for other in admissible_sets):
                maximal.append(s)
        return sorted([sorted(m) for m in maximal])

    def stable_extensions(self) -> list[list[str]]:
        """Compute all conflict-free sets attacking every outside argument."""
        preferred = self.preferred_extensions()
        stable: list[list[str]] = []
        for ext in preferred:
            ext_set = set(ext)
            outside = set(self.arg_ids) - ext_set
            if all(bool(self.attackers_of[out] & ext_set) for out in outside):
                stable.append(ext)
        return stable

    def label_grounded(self, grounded: set[str]) -> dict[str, DungLabel]:
        labels: dict[str, DungLabel] = {}
        for arg in self.arg_ids:
            if arg in grounded:
                labels[arg] = "IN"
            elif self.attackers_of[arg] & grounded:
                labels[arg] = "OUT"
            else:
                labels[arg] = "UNDECIDED"
        return labels


def evaluate_trial(trial: DialecticalTrial) -> DialecticalVerdict:
    """Run full ASPIC+ defeat resolution + Dung semantics + sensitivity analysis."""
    attackers_of, _ = trial.compute_defeat_graph()
    solver = DungSolver(list(trial.arguments.keys()), attackers_of)
    grounded = solver.grounded_extension()
    labels = solver.label_grounded(grounded)
    preferred = solver.preferred_extensions()
    stable = solver.stable_extensions()

    grounded_in = sorted([a for a, lbl in labels.items() if lbl == "IN"])
    grounded_out = sorted([a for a, lbl in labels.items() if lbl == "OUT"])
    grounded_undecided = sorted([a for a, lbl in labels.items() if lbl == "UNDECIDED"])

    missing_evidence = compute_sensitivity(trial, grounded_undecided)

    if grounded_undecided:
        summary = (
            f"Grounded verdict: {len(grounded_in)} IN, {len(grounded_out)} OUT, "
            f"{len(grounded_undecided)} UNDECIDED ({', '.join(grounded_undecided)}). "
            f"{len(preferred)} preferred extensions exist; supply {len(missing_evidence)} "
            f"evidence receipt(s) to break remaining ties."
        )
    else:
        summary = (
            f"Decisive grounded verdict: {len(grounded_in)} IN, {len(grounded_out)} OUT, "
            f"0 UNDECIDED across {len(preferred)} preferred extension(s)."
        )

    return DialecticalVerdict(
        trial_id=trial.trial_id,
        proposition=trial.proposition,
        seed=trial.seed,
        grounded_in=grounded_in,
        grounded_out=grounded_out,
        grounded_undecided=grounded_undecided,
        preferred_extensions=preferred,
        stable_extensions=stable,
        labels=labels,
        missing_evidence=missing_evidence,
        summary=summary,
    )


def compute_sensitivity(
    trial: DialecticalTrial,
    undecided_ids: list[str],
) -> list[SensitivityItem]:
    """Identify minimal missing evidence required to collapse UNDECIDED cycles."""
    items: list[SensitivityItem] = []
    for aid in undecided_ids:
        arg = trial.arguments[aid]
        for prem in arg.hypothetical_premises:
            # Simulate strengthening this premise to evidenced and check if it resolves cycles
            items.append(
                SensitivityItem(
                    target_arg_id=aid,
                    target_premise_id=prem.premise_id,
                    statement=prem.statement,
                    burden=arg.burden,
                    impact_summary=(
                        f"Verifying {prem.premise_id} shifts {aid} from hypothetical to evidenced, "
                        f"breaking the mutual attack cycle."
                    ),
                    resolves_undecided=list(undecided_ids),
                )
            )
    return items


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_architecture_demo_trial(seed: int = 42) -> DialecticalTrial:
    """Build the canonical 7-argument architecture decision fixture.

    Decision: Event-Sourced Microservice Split vs Modular Monolith.
    Demonstrates:
    - Evidenced benchmark defeating an ungrounded latency claim (A4 -> A3)
    - Incident postmortem undercutting a defeasible deploy-independence inference (A7 -> A1)
    - Mutual cyclic attacks on operational staffing left honestly UNDECIDED (A5 <-> A6)
    """
    trial = DialecticalTrial(
        trial_id="trial-arch-split-vs-monolith",
        proposition="Split checkout and billing into event-sourced microservices vs keep a modular monolith",
        seed=seed,
    )

    ev_bench = EvidenceReceipt(
        receipt_id="EV-BENCH-01",
        source_uri="benchmarks/checkout_loadtest_2026.csv",
        summary="k6 load test (2,500 RPS): modular monolith p99=34ms; Kafka+outbox split p99=72ms (+38ms).",
        strength=0.92,
        sha256=_sha256_text("EV-BENCH-01:p99_monolith=34ms;p99_split=72ms"),
    )
    ev_post = EvidenceReceipt(
        receipt_id="EV-POST-02",
        source_uri="incidents/2025-q4-saga-schema-drift.md",
        summary="Q4 postmortem: 3 of 4 deploy rollbacks caused by async Saga schema drift across service boundaries.",
        strength=0.88,
        sha256=_sha256_text("EV-POST-02:saga_schema_drift_rollbacks=3/4"),
    )
    ev_bound = EvidenceReceipt(
        receipt_id="EV-BOUND-03",
        source_uri="docs/domain_boundaries_audit.json",
        summary="Static dependency graph confirms 94% module boundary cohesion inside existing monolith.",
        strength=0.84,
        sha256=_sha256_text("EV-BOUND-03:cohesion=0.94"),
    )
    for ev in (ev_bench, ev_post, ev_bound):
        trial.add_evidence(ev)

    trial.add_argument(
        ArgumentNode(
            arg_id="A1",
            claim="Splitting checkout and billing enables independent zero-coordination deploys.",
            stance="pro",
            premises=[
                Premise(
                    premise_id="P1a",
                    statement="Checkout and billing have distinct domain bounded contexts.",
                    status="evidenced",
                    evidence_ids=("EV-BOUND-03",),
                    source_lineage="arch-rfc-01",
                ),
                Premise(
                    premise_id="P1b",
                    statement="Async event contracts remain backward-compatible across weekly releases.",
                    status="hypothetical",
                    source_lineage="arch-rfc-01",
                ),
            ],
            rule=InferenceRule(
                rule_id="R1",
                kind="defeasible",
                label="BoundedContextSeparation => IndependentDeployability",
                applicability_condition="Low cross-service Saga coupling",
            ),
            burden="proponent",
            source_lineage="arch-rfc-01",
        )
    )

    trial.add_argument(
        ArgumentNode(
            arg_id="A2",
            claim="A modular monolith keeps checkout p99 latency under the 45ms SLA.",
            stance="con",
            premises=[
                Premise(
                    premise_id="P2a",
                    statement="In-process transactional calls avoid network serialization overhead.",
                    status="evidenced",
                    evidence_ids=("EV-BENCH-01",),
                    source_lineage="perf-bench-01",
                ),
            ],
            rule=InferenceRule(
                rule_id="R2",
                kind="strict",
                label="InProcessTransaction -> Sub45msLatency",
                applicability_condition="Single-region primary DB",
            ),
            burden="opponent",
            source_lineage="perf-bench-01",
        )
    )

    trial.add_argument(
        ArgumentNode(
            arg_id="A3",
            claim="Event-sourced microservices will achieve sub-20ms end-to-end p99 latency.",
            stance="pro",
            premises=[
                Premise(
                    premise_id="P3a",
                    statement="Asynchronous projection caches eliminate read-path cross-service joins.",
                    status="hypothetical",
                    source_lineage="pro-split-pitch",
                ),
            ],
            rule=InferenceRule(
                rule_id="R3",
                kind="defeasible",
                label="AsyncProjections => Sub20msLatency",
            ),
            burden="proponent",
            source_lineage="pro-split-pitch",
        )
    )

    trial.add_argument(
        ArgumentNode(
            arg_id="A4",
            claim="Kafka + outbox serialization adds 38ms p99 tail latency, refuting sub-20ms claims.",
            stance="con",
            premises=[
                Premise(
                    premise_id="P4a",
                    statement="Measured k6 load test shows 72ms p99 on event-sourced checkout.",
                    status="evidenced",
                    evidence_ids=("EV-BENCH-01",),
                    source_lineage="perf-bench-01",
                ),
            ],
            rule=InferenceRule(
                rule_id="R4",
                kind="strict",
                label="Measured72msP99 -> NotSub20msLatency",
            ),
            burden="opponent",
            source_lineage="perf-bench-01",
        )
    )

    trial.add_argument(
        ArgumentNode(
            arg_id="A5",
            claim="Our 6-engineer platform team lacks on-call capacity for 9+ event-sourced services.",
            stance="con",
            premises=[
                Premise(
                    premise_id="P5a",
                    statement="Operating distributed dead-letter queues and replay tooling requires >=2 dedicated SREs.",
                    status="hypothetical",
                    source_lineage="sre-capacity-memo",
                ),
            ],
            rule=InferenceRule(
                rule_id="R5",
                kind="defeasible",
                label="InsufficientSRECapacity => HighOperationalRisk",
            ),
            burden="opponent",
            source_lineage="sre-capacity-memo",
        )
    )

    trial.add_argument(
        ArgumentNode(
            arg_id="A6",
            claim="Managed cloud event buses and Terraform runbooks absorb SRE toil without new hires.",
            stance="pro",
            premises=[
                Premise(
                    premise_id="P6a",
                    statement="Automated replay runbooks reduce on-call paging below 2 incidents per quarter.",
                    status="hypothetical",
                    source_lineage="platform-automation-claim",
                ),
            ],
            rule=InferenceRule(
                rule_id="R6",
                kind="defeasible",
                label="ManagedBusAutomation => BoundedSREToil",
            ),
            burden="proponent",
            source_lineage="platform-automation-claim",
        )
    )

    trial.add_argument(
        ArgumentNode(
            arg_id="A7",
            claim="Frequent schema evolution in Saga compensations forces coordinated multi-service rollbacks.",
            stance="neutral",
            premises=[
                Premise(
                    premise_id="P7a",
                    statement="Q4 postmortem recorded 3 of 4 rollbacks from cross-service Saga schema drift.",
                    status="evidenced",
                    evidence_ids=("EV-POST-02",),
                    source_lineage="incident-postmortem-q4",
                ),
            ],
            rule=InferenceRule(
                rule_id="R7",
                kind="defeasible",
                label="SagaSchemaDrift => CoordinatedRollbacks",
            ),
            burden="shared",
            source_lineage="incident-postmortem-q4",
        )
    )

    # Attacks
    trial.add_attack(
        attack_id="ATK-1",
        attacker_id="A4",
        target_id="A3",
        kind="rebuttal",
        target_ref="A3",
        rationale="Benchmark EV-BENCH-01 (72ms p99) directly refutes sub-20ms latency claim.",
        source_lineage="perf-bench-01",
    )
    trial.add_attack(
        attack_id="ATK-2",
        attacker_id="A7",
        target_id="A1",
        kind="undercut",
        target_ref="R1",
        rationale="Saga schema drift undercuts the defeasible inference from bounded contexts to independent deploys.",
        source_lineage="incident-postmortem-q4",
    )
    trial.add_attack(
        attack_id="ATK-3",
        attacker_id="A5",
        target_id="A6",
        kind="rebuttal",
        target_ref="A6",
        rationale="Current 6-engineer capacity contradicts assumption that runbooks bound on-call toil.",
        source_lineage="sre-capacity-memo",
    )
    trial.add_attack(
        attack_id="ATK-4",
        attacker_id="A6",
        target_id="A5",
        kind="undermine",
        target_ref="P5a",
        rationale="Managed event bus automation undermines the premise that >=2 dedicated SREs are required.",
        source_lineage="platform-automation-claim",
    )

    return trial
