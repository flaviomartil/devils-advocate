"""Reusable helper script to evaluate an ASPIC+ JSON trial fixture."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from devils_advocate.engine import DialecticalTrial, build_architecture_demo_trial, evaluate_trial
from devils_advocate.reports import format_output


def main() -> int:
    if len(sys.argv) > 1:
        data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        trial = DialecticalTrial.from_dict(data)
    else:
        trial = build_architecture_demo_trial()
    fmt = sys.argv[2] if len(sys.argv) > 2 else "text"
    verdict = evaluate_trial(trial)
    print(format_output(trial, fmt, verdict, no_color=True, verbose=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
