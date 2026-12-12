"""Unit tests for ASPIC+ argumentation and Dung Abstract Argumentation solver."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from devils_advocate.engine import (
    DialecticalTrial,
    DungSolver,
    build_architecture_demo_trial,
    evaluate_trial,
)
from devils_advocate.models import ArgumentNode, InferenceRule, Premise


class TestEngine(unittest.TestCase):
    def test_demo_trial_structure_and_verdict(self) -> None:
        trial = build_architecture_demo_trial(seed=42)
        self.assertEqual(len(trial.arguments), 7)
        verdict = evaluate_trial(trial)

        # A2 (monolith SLA), A4 (benchmark rebuttal), A7 (postmortem undercut) are IN
        self.assertEqual(verdict.grounded_in, ["A2", "A4", "A7"])
        # A3 (ungrounded sub-20ms) and A1 (undercut independent deploys) are OUT
        self.assertEqual(verdict.grounded_out, ["A1", "A3"])
        # A5 <-> A6 staffing cycle remains honestly UNDECIDED
        self.assertEqual(verdict.grounded_undecided, ["A5", "A6"])

        self.assertEqual(
            verdict.preferred_extensions,
            [["A2", "A4", "A5", "A7"], ["A2", "A4", "A6", "A7"]],
        )
        self.assertEqual(
            verdict.stable_extensions,
            [["A2", "A4", "A5", "A7"], ["A2", "A4", "A6", "A7"]],
        )
        self.assertGreaterEqual(len(verdict.missing_evidence), 2)

    def test_paraphrase_deduplication_by_source_lineage(self) -> None:
        trial = build_architecture_demo_trial()
        initial_count = len(trial.attacks)
        edge, dedup = trial.add_attack(
            attack_id="ATK-DUP",
            attacker_id="A4",
            target_id="A3",
            kind="rebuttal",
            target_ref="A3",
            rationale="Paraphrase: benchmark proves sub-20ms is impossible.",
            source_lineage="perf-bench-01",
        )
        self.assertTrue(dedup)
        self.assertEqual(len(trial.attacks), initial_count)
        self.assertIn("ATK-DUP", edge.deduplicated_aliases)

    def test_strict_evidenced_argument_blocks_hypothetical_rebuttal(self) -> None:
        trial = DialecticalTrial(trial_id="t1", proposition="Strict vs Hypothetical")
        trial.add_argument(
            ArgumentNode(
                arg_id="S1",
                claim="Strict evidenced claim",
                stance="pro",
                premises=[Premise("PS1", "Measured fact", status="evidenced")],
                rule=InferenceRule("RS1", "strict", "Fact -> Claim"),
            )
        )
        trial.add_argument(
            ArgumentNode(
                arg_id="H1",
                claim="Hypothetical counter",
                stance="con",
                premises=[Premise("PH1", "Guess", status="hypothetical")],
                rule=InferenceRule("RH1", "defeasible", "Guess => Counter"),
            )
        )
        trial.add_attack(
            attack_id="ATK-H",
            attacker_id="H1",
            target_id="S1",
            kind="rebuttal",
            target_ref="S1",
            rationale="Hypothetical rebuttal",
        )
        verdict = evaluate_trial(trial)
        self.assertEqual(verdict.grounded_in, ["H1", "S1"])

    def test_dung_odd_cycle_has_no_stable_extension(self) -> None:
        solver = DungSolver(
            ["X", "Y", "Z"],
            {"X": {"Z"}, "Y": {"X"}, "Z": {"Y"}},
        )
        self.assertEqual(solver.grounded_extension(), set())
        self.assertEqual(solver.preferred_extensions(), [[]])
        self.assertEqual(solver.stable_extensions(), [])


if __name__ == "__main__":
    unittest.main()
