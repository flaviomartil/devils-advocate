"""Stdio MCP 2026 JSON-RPC 2.0 server for The Devil's Advocate."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO

from . import __version__
from .engine import DialecticalTrial, build_architecture_demo_trial, evaluate_trial
from .models import ArgumentNode, InferenceRule, Premise
from .policy import ActionIntent
from .storage import TrialStore, to_jsonld

SERVER_INFO = {
    "name": "devils-advocate",
    "version": __version__,
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "devil_challenge",
        "description": "Start a new ASPIC+ dialectical trial for a decision proposition.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "trial_id": {"type": "string"},
                "proposition": {"type": "string"},
                "seed": {"type": "integer", "default": 42},
            },
            "required": ["trial_id", "proposition"],
        },
    },
    {
        "name": "devil_add_argument",
        "description": "Add a structured ASPIC+ argument with premises and rule.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "trial_id": {"type": "string"},
                "arg_id": {"type": "string"},
                "claim": {"type": "string"},
                "stance": {"type": "string", "enum": ["pro", "con", "neutral"]},
                "premise": {"type": "string"},
                "evidenced": {"type": "boolean", "default": False},
                "rule_kind": {"type": "string", "enum": ["strict", "defeasible"], "default": "defeasible"},
            },
            "required": ["trial_id", "arg_id", "claim", "stance", "premise"],
        },
    },
    {
        "name": "devil_attack",
        "description": "Add an ASPIC+ rebuttal, undermine, or undercut edge with paraphrase deduplication.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "trial_id": {"type": "string"},
                "attack_id": {"type": "string"},
                "attacker_id": {"type": "string"},
                "target_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["rebuttal", "undermine", "undercut"]},
                "target_ref": {"type": "string"},
                "rationale": {"type": "string"},
                "source_lineage": {"type": "string", "default": ""},
            },
            "required": ["trial_id", "attack_id", "attacker_id", "target_id", "kind", "target_ref", "rationale"],
        },
    },
    {
        "name": "devil_verdict",
        "description": "Compute Dung Grounded, Preferred, and Stable extensions plus UNDECIDED sensitivity.",
        "inputSchema": {
            "type": "object",
            "properties": {"trial_id": {"type": "string"}},
        },
    },
    {
        "name": "devil_verify",
        "description": "Verify the SQLite WAL SHA-256 event log hash chain.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "devil_export",
        "description": "Export a trial and verdict as canonical JSON-LD.",
        "inputSchema": {
            "type": "object",
            "properties": {"trial_id": {"type": "string"}},
        },
    },
]


class MCPServer:
    """Minimal deterministic stdio JSON-RPC 2.0 MCP server."""

    def __init__(self, db_path: Path, workspace_root: Path | None = None) -> None:
        self.store = TrialStore(db_path, workspace_root=workspace_root)
        self.memory_trials: dict[str, DialecticalTrial] = {
            "trial-arch-split-vs-monolith": build_architecture_demo_trial()
        }

    def _get_trial(self, trial_id: str | None) -> DialecticalTrial:
        tid = trial_id or "trial-arch-split-vs-monolith"
        loaded = self.store.load_trial(tid)
        if loaded is not None:
            return loaded
        if tid in self.memory_trials:
            return self.memory_trials[tid]
        raise KeyError(f"Trial '{tid}' not found.")

    def handle_request(self, req: dict[str, Any]) -> dict[str, Any] | None:
        method = req.get("method", "")
        req_id = req.get("id")
        params = req.get("params") or {}

        if method == "notifications/initialized":
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {"tools": {}},
                    "serverInfo": SERVER_INFO,
                },
            }

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

        if method == "tools/call":
            name = params.get("name", "")
            args = params.get("arguments") or {}
            try:
                result_obj = self._call_tool(name, args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(result_obj, indent=2)}],
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error: {exc}"}],
                        "isError": True,
                    },
                }

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def _call_tool(self, name: str, args: dict[str, Any]) -> Any:
        if name == "devil_challenge":
            trial = DialecticalTrial(
                trial_id=args["trial_id"],
                proposition=args["proposition"],
                seed=int(args.get("seed", 42)),
            )
            self.memory_trials[trial.trial_id] = trial
            intent = ActionIntent.create("challenge", self.store.db_path, trial.to_dict())
            self.store.append_event(trial, "challenge", trial.to_dict(), intent)
            return {"trial_id": trial.trial_id, "status": "created"}

        if name == "devil_add_argument":
            trial = self._get_trial(args["trial_id"])
            arg = ArgumentNode(
                arg_id=args["arg_id"],
                claim=args["claim"],
                stance=args["stance"],
                premises=[
                    Premise(
                        premise_id=f"P-{args['arg_id']}",
                        statement=args["premise"],
                        status="evidenced" if args.get("evidenced") else "hypothetical",
                    )
                ],
                rule=InferenceRule(
                    rule_id=f"R-{args['arg_id']}",
                    kind=args.get("rule_kind", "defeasible"),
                    label=f"RuleFor_{args['arg_id']}",
                ),
            )
            trial.add_argument(arg)
            self.memory_trials[trial.trial_id] = trial
            intent = ActionIntent.create("add-argument", self.store.db_path, arg.to_dict())
            self.store.append_event(trial, "add-argument", arg.to_dict(), intent)
            return arg.to_dict()

        if name == "devil_attack":
            trial = self._get_trial(args["trial_id"])
            edge, dedup = trial.add_attack(
                attack_id=args["attack_id"],
                attacker_id=args["attacker_id"],
                target_id=args["target_id"],
                kind=args["kind"],
                target_ref=args["target_ref"],
                rationale=args["rationale"],
                source_lineage=args.get("source_lineage", ""),
            )
            self.memory_trials[trial.trial_id] = trial
            intent = ActionIntent.create("attack", self.store.db_path, edge.to_dict())
            self.store.append_event(trial, "attack", edge.to_dict(), intent)
            return {"edge": edge.to_dict(), "deduplicated": dedup}

        if name == "devil_verdict":
            trial = self._get_trial(args.get("trial_id"))
            return evaluate_trial(trial).to_dict()

        if name == "devil_verify":
            ok, count, msg = self.store.verify_chain()
            return {"ok": ok, "events": count, "message": msg}

        if name == "devil_export":
            trial = self._get_trial(args.get("trial_id"))
            return to_jsonld(trial)

        raise ValueError(f"Unknown tool: {name}")

    def serve(self, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> None:
        for line in stdin:
            raw = line.strip()
            if not raw:
                continue
            try:
                req = json.loads(raw)
            except json.JSONDecodeError:
                continue
            resp = self.handle_request(req)
            if resp is not None:
                stdout.write(json.dumps(resp) + "\n")
                stdout.flush()
