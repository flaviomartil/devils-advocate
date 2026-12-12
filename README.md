<p align="center">
  <img src="assets/logo.png" alt="The Devil's Advocate logo" width="220" />
</p>

<h1 align="center">The Devil's Advocate</h1>

<p align="center"><em>Every good idea deserves a good opponent.</em></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-9e2a3b.svg" alt="MIT License" /></a>
  <a href="https://github.com/himanshu5trpth/devils-advocate/releases"><img src="https://img.shields.io/badge/version-0.1.0-d4a64a.svg" alt="Version 0.1.0" /></a>
  <a href="plugin.json"><img src="https://img.shields.io/badge/platforms-Claude%20%7C%20Antigravity%20%7C%20Codex-4b7bec.svg" alt="Platforms" /></a>
  <a href=".github/workflows/ci.yml"><img src="https://github.com/himanshu5trpth/devils-advocate/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
</p>

**The Devil's Advocate** (`devil`, `/devil`) is a neurosymbolic ASPIC+ structured argumentation and Dung Abstract Argumentation engine. Instead of generating vague pro-and-con bullet lists, it compiles proposals into explicit premise hyperedges, strict vs. defeasible inference rules, evidence receipts, and typed attack graphs (rebuttal, undermine, undercut), then computes exact **Grounded**, **Preferred**, and **Stable** extensions while leaving genuine ties honestly `UNDECIDED`.

## Why it matters and who benefits

- **Software & systems engineers**: Stress-test architecture RFCs (for example, microservice splits vs. modular monoliths) before committing engineering quarters to ungrounded latency or staffing assumptions.
- **Researchers & peer reviewers**: Audit claims and counterclaims with explicit burden-of-proof assignments and reproducible JSON-LD provenance.
- **Students & analysts**: Inspect step-by-step Dung characteristic defense fixed points and see which single missing evidence receipt breaks an `UNDECIDED` cycle.
- **Decision teams**: Replace loud opinions with a dark-mode interactive HTML dossier showing which claims survive scrutiny and why.

## How it works

![Quick Overview](assets/overview.png)

## See it run

![The Devil's Advocate Demo](assets/demo.gif)

Full terminal output from the demo run is recorded in [assets/demo-transcript.txt](assets/demo-transcript.txt).

## Platform packages

| Host | Discovery / Manifest | Invocation |
| :--- | :--- | :--- |
| **Claude Code** | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `skills/devil/SKILL.md` | `/devil` or MCP tools |
| **Antigravity** | `.agents/plugins/marketplace.json`, `plugin.json`, `skills/devil/SKILL.md` | `/devil` or MCP tools |
| **ChatGPT / Codex** | `plugin.json`, `skills/devils-advocate/SKILL.md` | Skill / MCP bridge |
| **Terminal CLI** | `devil` (POSIX), `devil.cmd` (Windows), `pyproject.toml` | `devil --help` |

## Install

### Claude Code
```bash
claude plugin marketplace add himanshu5trpth/devils-advocate
claude plugin install devils-advocate@devils-advocate-marketplace
```

### Antigravity
```bash
git clone https://github.com/himanshu5trpth/devils-advocate.git
# Point Antigravity plugin discovery to the cloned directory (.agents/plugins/marketplace.json)
```

### ChatGPT / Codex
```bash
git clone https://github.com/himanshu5trpth/devils-advocate.git
cd devils-advocate
./devil install-host codex
```

### Local Python (`pip`) or direct ZIP
```bash
pip install git+https://github.com/himanshu5trpth/devils-advocate.git
```
Or download the [repository ZIP](https://github.com/himanshu5trpth/devils-advocate/archive/refs/heads/main.zip), extract it, and run `./devil --help` (Linux/macOS) or `devil.cmd --help` (Windows).

## Quick start

```bash
# 1. Check runtime, policy gates, and WAL store
devil doctor

# 2. Run the 7-argument architecture split vs. monolith trial
devil --verbose demo

# 3. Export the dark-mode interactive HTML dossier
devil --format html --output dossier.html demo

# 4. Identify minimal missing evidence to break UNDECIDED ties
devil sensitivity
```

## Detailed workflow

![Full Component Architecture](assets/architecture.png)

1. **Steelman & Assumption Trial (`challenge`, `add-argument`)**: Every claim is structured with jointly necessary `Premise` hyperedges, an `InferenceRule` (`strict` vs. `defeasible`), `evidenced` vs. `hypothetical` epistemic status, and a `BurdenOfProof` (`proponent`, `opponent`, `shared`).
2. **Objection Graph & Rebuttal Desk (`attack`)**: Attacks are typed as `rebuttal` (conclusion), `undermine` (premise), or `undercut` (defeasible rule applicability). Paraphrases sharing the same `source_lineage` are deduplicated automatically.
3. **ASPIC+ Defeat Resolution**: Strict rules cannot be undercut, and `evidenced` premises resist `hypothetical`-only undermines.
4. **Dung Semantics & Sensitivity (`verdict`, `sensitivity`)**: Computes the exact Grounded extension (least fixed point of the characteristic defense operator), all Preferred extensions (maximal admissible sets), and Stable extensions. Genuine mutual attack cycles stay `UNDECIDED` alongside the minimal missing evidence required to resolve them.
5. **Safety & Tamper-Evident Log (`verify`, `export`)**: Read-only by default; state mutations require a digest-bound `ActionIntent` and path containment, recorded in a SHA-256 hash-chained SQLite WAL log with canonical JSON-LD export.

## Commands and options

Global flags: `--help`, `--version`, `--config <path>`, `--output <path>`, `--format {text,json,jsonld,markdown,html}`, `--verbose`, `--quiet`, `--dry-run`, `--no-color`.

Subcommands: `doctor`, `demo`, `inspect`, `challenge`, `add-argument`, `attack`, `verdict`, `sensitivity`, `verify`, `export`, `mcp`, `install-host {claude,antigravity,codex}`.

## Testing

```bash
python -m unittest discover -s tests -v
```

## License

MIT License. Copyright (c) 2026 Himanshu Tripathi. See [LICENSE](LICENSE).
