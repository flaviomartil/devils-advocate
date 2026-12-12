---
name: devils-advocate
description: Stress-test any architecture, research claim, or strategy using ASPIC+ structured argumentation and exact Dung extension semantics (Grounded, Preferred, Stable). Use when the user asks to play devil's advocate, challenge an idea, find hidden assumptions, or evaluate competing claims with evidence receipts.
---

# The Devil's Advocate (`/devil`)

Every good idea deserves a good opponent. This skill structures a decision into an ASPIC+ argumentation framework and solves exact Dung extensions instead of producing hand-wavy pro/con bullet lists.

## When to use
- Stress-testing an engineering RFC, microservice split, or system architecture.
- Auditing a research hypothesis or policy proposal for ungrounded premises.
- Resolving competing claims while preserving honest `UNDECIDED` cycles and identifying the minimal evidence needed to break ties.

## Workflow
1. **Steelman & Trial Setup**: Run `devil challenge` or `devil demo` to structure claims into `Premise` hyperedges, `InferenceRule` (`strict` vs `defeasible`), `EvidenceReceipt` vs `hypothetical` labels, and `BurdenOfProof`.
2. **Objection Graph**: Record `rebuttal` (attacks conclusion), `undermine` (attacks premise), or `undercut` (attacks rule applicability) edges with `devil attack`. Paraphrases sharing source lineage are automatically deduplicated.
3. **Verdict & Sensitivity**: Run `devil verdict` and `devil sensitivity` to compute Grounded (`IN`/`OUT`/`UNDECIDED`), Preferred, and Stable extensions, plus the minimal missing evidence required to break ties.
4. **Dossier Export**: Export interactive dark-mode HTML (`--format html`), canonical JSON-LD (`--format jsonld`), or Markdown (`--format markdown`).

## Reusable Artifacts
- `scripts/run_trial.py`: Deterministic standalone helper that loads a JSON decision fixture and prints or exports the ASPIC+ & Dung verdict.
- `references/worked_examples.md`: Worked input/output pairs for architecture and research claims.
- `assets/architecture_decision_template.json`: Ready-to-edit ASPIC+ trial template.
