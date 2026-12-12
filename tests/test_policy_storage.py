"""Unit tests for safety policy, ActionIntent, SQLite WAL storage, and JSON-LD."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from devils_advocate.engine import build_architecture_demo_trial
from devils_advocate.policy import ActionIntent, PolicyViolationError, ensure_contained_path
from devils_advocate.storage import TrialStore, to_jsonld


class TestPolicyAndStorage(unittest.TestCase):
    def test_read_only_default_blocks_unapproved_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = TrialStore(root / "trials.db", workspace_root=root)
            trial = build_architecture_demo_trial()
            with self.assertRaises(PolicyViolationError):
                store.append_event(trial, "demo", trial.to_dict(), intent=None)

    def test_action_intent_digest_and_chain_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = root / "trials.db"
            store = TrialStore(db_path, workspace_root=root)
            trial = build_architecture_demo_trial()
            payload = trial.to_dict()
            intent = ActionIntent.create("demo", db_path, payload)
            entry_hash = store.append_event(trial, "demo", payload, intent)
            self.assertEqual(len(entry_hash), 64)

            ok, count, _ = store.verify_chain()
            self.assertTrue(ok)
            self.assertEqual(count, 1)

            loaded = store.load_trial(trial.trial_id)
            self.assertIsNotNone(loaded)
            self.assertEqual(len(loaded.arguments), 7)

            # Tampered payload fails digest check
            with self.assertRaises(PolicyViolationError):
                store.append_event(trial, "demo", {"tampered": True}, intent)

    def test_path_containment_rejects_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "sandbox"
            root.mkdir()
            outside = Path(tmp) / "outside.db"
            with self.assertRaises(PolicyViolationError):
                ensure_contained_path(outside, root)

    def test_jsonld_export_contains_context_and_verdict(self) -> None:
        trial = build_architecture_demo_trial()
        doc = to_jsonld(trial)
        self.assertIn("@context", doc)
        self.assertEqual(doc["@type"], "DialecticalTrial")
        self.assertEqual(doc["verdict"]["groundedExtension"], ["A2", "A4", "A7"])


if __name__ == "__main__":
    unittest.main()
