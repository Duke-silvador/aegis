# AGENTS.md — AEGIS-LOG

## Mission
AEGIS-LOG is a **synthetic, fictional prototype** of a contested-logistics / supply-chain resilience multi-agent decision aid. It is **not a real military system** and must never be described as one.

## Non-negotiable rules
- **Synthetic data only.** Never add real classified/operational data.
- **Hard constraints stay hard.** Restricted zones and blocked nodes are removed from the routing graph, never modeled as soft penalties.
- **LLMs never decide.** LLM output must NEVER feed the solver, never change orders, never select routes. LLMs only explain/display.
- **Human approval only.** Only the human-approval path may record an approved order, and it must write to the audit log.
- **Guardian first.** Every inbound event passes through `aegis/guardian.py` validation before any agent uses it.
- **No secrets in git.** Use env vars / `.env` (gitignored). The app must run fully WITHOUT any API key (deterministic/mock fallback).
- **Core stays stdlib-only.** Heavy dependencies are optional extras in `requirements*.txt` with graceful `ImportError` fallbacks.
- **No weakened tests.** Add tests for every feature. Never delete or weaken a test to make things pass.
- **Green before commit.** Run `python -m unittest discover -s tests -t .` after each task; commit only when fully green.
- **One commit per task.** Append to `PROGRESS.md` (task, files changed, test count, decisions). If blocked, write `BLOCKERS.md`, implement the best offline-safe alternative, and continue.
- **CI is the definition of done.** DONE means GitHub Actions is green on the pushed commit; never write action versions from memory; ask the user to confirm Actions. Pin every third-party GitHub Action to a full 40-character commit SHA (with the version as a trailing comment), never a mutable tag.
- **Before changing workflows, run scripts/verify_actions.py.** It resolves every `uses:` (including nested dependencies) and must exit 0.

## Working conventions
- Extend existing modules; do not rewrite from scratch.
- Keep the simulator as an independent re-verification of solver output (defense in depth).
- Prefer small, auditable, deterministic behavior. Seed any randomness.
- Windows + Linux compatible commands/docs.
