"""SQLite WAL event log, tamper-evident hash chain, and canonical JSON-LD export."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .engine import DialecticalTrial, evaluate_trial
from .models import DialecticalVerdict
from .policy import ActionIntent, guard_mutation


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class TrialStore:
    """SQLite WAL-backed dialectical event log and trial snapshot store."""

    def __init__(self, db_path: Path, workspace_root: Path | None = None) -> None:
        self.db_path = Path(db_path)
        self.workspace_root = workspace_root

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                trial_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                entry_hash TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                trial_id TEXT PRIMARY KEY,
                trial_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        return conn

    def append_event(
        self,
        trial: DialecticalTrial,
        event_type: str,
        payload: dict[str, Any],
        intent: ActionIntent | None,
    ) -> str:
        """Append an event and update trial snapshot under ActionIntent guard."""
        guard_mutation(
            intent,
            payload,
            workspace_root=self.workspace_root,
            target_path=self.db_path,
        )
        now = datetime.now(timezone.utc).isoformat()
        payload_json = _canonical_json(payload)
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT entry_hash FROM events ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            prev_hash = row[0] if row else "0" * 64
            entry_hash = _sha256(f"{prev_hash}|{trial.trial_id}|{event_type}|{payload_json}|{now}")
            conn.execute(
                """
                INSERT INTO events (trial_id, event_type, payload_json, created_at, prev_hash, entry_hash)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (trial.trial_id, event_type, payload_json, now, prev_hash, entry_hash),
            )
            conn.execute(
                """
                INSERT INTO snapshots (trial_id, trial_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(trial_id) DO UPDATE SET
                    trial_json=excluded.trial_json,
                    updated_at=excluded.updated_at
                """,
                (trial.trial_id, _canonical_json(trial.to_dict()), now),
            )
            conn.commit()
        return entry_hash

    def load_trial(self, trial_id: str) -> DialecticalTrial | None:
        if not self.db_path.exists():
            return None
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT trial_json FROM snapshots WHERE trial_id = ?",
                (trial_id,),
            ).fetchone()
        if row is None:
            return None
        return DialecticalTrial.from_dict(json.loads(row[0]))

    def list_trials(self) -> list[str]:
        if not self.db_path.exists():
            return []
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT trial_id FROM snapshots ORDER BY updated_at DESC").fetchall()
        return [r[0] for r in rows]

    def verify_chain(self) -> tuple[bool, int, str]:
        """Verify the SHA-256 event log chain."""
        if not self.db_path.exists():
            return True, 0, "No event log present yet (empty chain valid)."
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT seq, trial_id, event_type, payload_json, created_at, prev_hash, entry_hash "
                "FROM events ORDER BY seq ASC"
            ).fetchall()
        expected_prev = "0" * 64
        for seq, trial_id, event_type, payload_json, created_at, prev_hash, entry_hash in rows:
            if prev_hash != expected_prev:
                return False, len(rows), f"Chain break at seq {seq}: prev_hash mismatch."
            recomputed = _sha256(f"{prev_hash}|{trial_id}|{event_type}|{payload_json}|{created_at}")
            if recomputed != entry_hash:
                return False, len(rows), f"Tamper detected at seq {seq}: entry_hash mismatch."
            expected_prev = entry_hash
        return True, len(rows), f"Verified {len(rows)} event(s) in WAL hash chain."


def to_jsonld(trial: DialecticalTrial, verdict: DialecticalVerdict | None = None) -> dict[str, Any]:
    """Export trial and verdict as canonical JSON-LD."""
    if verdict is None:
        verdict = evaluate_trial(trial)
    _, defeat_evals = trial.compute_defeat_graph()
    return {
        "@context": {
            "@vocab": "https://w3id.org/aspic-plus#",
            "dung": "https://w3id.org/dung-af#",
            "prov": "http://www.w3.org/ns/prov#",
            "schema": "https://schema.org/",
            "trialId": "schema:identifier",
            "proposition": "schema:name",
            "arguments": "dung:hasArgument",
            "attacks": "dung:hasAttack",
            "groundedExtension": "dung:groundedExtension",
            "preferredExtensions": "dung:preferredExtensions",
            "stableExtensions": "dung:stableExtensions",
        },
        "@type": "DialecticalTrial",
        "trialId": trial.trial_id,
        "proposition": trial.proposition,
        "seed": trial.seed,
        "evidence": [ev.to_dict() for ev in trial.evidence.values()],
        "arguments": [arg.to_dict() for arg in trial.arguments.values()],
        "attacks": [
            {**atk.to_dict(), "evaluation": eval_item}
            for atk, eval_item in zip(trial.attacks, defeat_evals)
        ],
        "verdict": {
            "groundedExtension": verdict.grounded_in,
            "groundedOut": verdict.grounded_out,
            "groundedUndecided": verdict.grounded_undecided,
            "preferredExtensions": verdict.preferred_extensions,
            "stableExtensions": verdict.stable_extensions,
            "labels": verdict.labels,
            "missingEvidence": [m.to_dict() for m in verdict.missing_evidence],
            "summary": verdict.summary,
        },
    }
