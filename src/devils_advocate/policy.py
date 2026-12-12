"""Safety policy, read-only default enforcement, path containment, and ActionIntent."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


class PolicyViolationError(PermissionError):
    """Raised when an operation violates read-only or path-containment policy."""


@dataclass(frozen=True)
class ActionIntent:
    """Digest-bound intent token authorizing a state-mutating operation."""

    action: str
    target_path: str
    dry_run: bool
    payload_sha256: str
    approved: bool = True

    @classmethod
    def create(cls, action: str, target_path: Path, payload: Any, dry_run: bool = False) -> ActionIntent:
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return cls(
            action=action,
            target_path=str(target_path),
            dry_run=dry_run,
            payload_sha256=digest,
            approved=True,
        )

    def verify_digest(self, payload: Any) -> bool:
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return self.approved and self.payload_sha256 == expected

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def ensure_contained_path(candidate: Path, workspace_root: Path) -> Path:
    """Resolve candidate and verify it stays strictly within workspace_root."""
    resolved_root = workspace_root.resolve()
    resolved_candidate = candidate.resolve()
    try:
        resolved_candidate.relative_to(resolved_root)
    except ValueError as exc:
        raise PolicyViolationError(
            f"Path containment violation: '{resolved_candidate}' escapes '{resolved_root}'."
        ) from exc
    return resolved_candidate


def guard_mutation(
    intent: ActionIntent | None,
    payload: Any,
    *,
    workspace_root: Path | None = None,
    target_path: Path | None = None,
) -> None:
    """Enforce read-only default unless a valid, digest-bound ActionIntent is supplied."""
    if intent is None:
        raise PolicyViolationError(
            "Read-only mode active: state mutation requires a digest-bound ActionIntent."
        )
    if intent.dry_run:
        raise PolicyViolationError(
            "Dry-run mode active: refusing to write to disk."
        )
    if not intent.verify_digest(payload):
        raise PolicyViolationError(
            "ActionIntent digest mismatch: payload changed after intent approval."
        )
    if workspace_root is not None and target_path is not None:
        ensure_contained_path(target_path, workspace_root)
