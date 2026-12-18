# Next Actions (priority order)

## Reorder — 2026-12-13 (Persistence Identity CLOSED, frozen; regression lane DONE)
- **T1/T2/T3 DONE (2026-12-13, env fix only):** `pytest-asyncio==1.4.0` installed into `.venv` via `uv pip` (import verified 1.4.0) — sole cause of all 30 async failures; zero production code/test/config changes, no test weakening. Per-file after-fix: discord 2 passed, model_switch 23 passed, vision 28 passed; `test_api_bind_failure_unwinds_control_db_and_reservation` PASS (normal_runtime_boot 2 passed). Final 11-file regression: 143 passed / 0 failed / 2 errors (see TEST_STATUS.md Run P). Classification: (a) env/config.
- **Next migration:** roadmap Step 2 `agent.redact` finder already landed in tree (other lane); Step 3 `utils` DONE 2026-12-13 (see TEST_STATUS Run Q). Next is owner-directed Step 4 (`nyvora.cli` slices).
- **T4 (documented limitation, not active work):** baseline 2E identities unrecoverable — future baselines must capture full `-q` redirect incl. ERROR lines; do not claim error identity match.
- The numbered list below is retained; the items above take priority over it.

1. Make the canonical test suite runnable to completion: run `scripts/run_tests.sh` in chunks (per directory) in the background, record pass/fail per directory in TEST_STATUS.md. Do NOT claim a green baseline until that is done.
2. Triage the 187 failures from the partial baseline (kanban, irc identity, automation blueprints, xai video) — determine env-caused vs real upstream breakage. Record in CURRENT_BLOCKERS.md.
3. ~~Decide the rename scope with the owner~~ **Done 2026-12-12** (ADR-0002): NYVORA sole user-facing identity, `nyvora` command, `NYVORA_HOME`. Implemented + verified locally (see `.nyvora/reports/`). Publish remains blocked pending owner approval.
4. ADR-0003: distribution/repository rename + NYVORA git remote (never push to the NousResearch origin).
5. Phase 1 first increment: design the memory provenance schema before writing code.
6. Phase 1: model-independent provider abstraction — inspect `providers/base.py` (ProviderProfile) and decide whether to extend it or add a NYVORA layer above it.

7. ADR-0003 next units (owner-gated order): nyvora.scope → nyvora.dir_acl → remaining nyvora.constants bulk → utils (second wave). Constants path set DONE 2026-12-12 (see reports/CONSTANTS_MIGRATION.md).
- Step 2 redact DONE 2026-12-13 (see REDACT_MIGRATION.md). Remaining env gap: install jsonschema into .venv (uv.lock 4.26.0) to clear the 1 delegated-schema test. Next migration step per roadmap pending owner direction.
