# PROJECT STATE — PRIMARY SOURCE OF TRUTH

> **Active recovery checkpoint — 2026-12-13 (work in progress).** Current branch is `nyvora/phase-0-foundation`, observed HEAD `05bae7b310130953da10a2ba49948e0bad5765cd`; large preexisting migration changes are preserved. Resume evidence: `reports/resume-2026-12-13/RECOVERY_BASELINE.md`. Persistence Identity remains closed/frozen; main LICENSE unchanged. No commit, push, deploy, reset, checkout, stash, or clean is authorized. Current task is Cron closure and related migration/runtime verification, not restarting earlier roadmap steps.
>
> Cron preliminary checks passed 30 cold import rounds and 44 identity/guard tests, but these DO NOT close Cron. Independent review identified three deterministic verification requirements: admission during natural parent loading, failed-parent paired-name cleanup/retry, and from-list visibility of unfinished children. See `reports/cron-resume-2026-12-13/INDEPENDENT_REVIEW.md`. Initial full Cron slice stopped without a final result; shared CLI resource-root failures and the three identity cases are being repaired by separate owners. Original lingering test processes were confirmed stopped.
>
> Approvals fixture migration: canonical 83 passed, zero failures. Runtime evidence: help/version for three NYVORA commands, isolated config operations, and a real agent turn against a loopback model passed. jsonschema 4.26.0 is available and directly declared; full delegated-schema file now passes 21/21, and persistent checkout ACP check exits 0 with PM-built sidecar activation. Renamed remote repository/service addresses returned 404/DNS failures; publication destinations remain unresolved. No release-ready claim is supported. Runtime evidence: `reports/runtime-resume-2026-12-13/REPORT.md`.

## What NYVORA is
NYVORA AGENT — a personal intelligence system built as a layered product on the official NYVORA AGENT (MIT, Nous Research). Vision: see MASTER_VISION.md.

## Current development status
**Phase 0 — Foundation audit + identity transformation + ADR-0003 constants migration: implemented locally, verification done, NOT published. Update 2026-12-13: Persistence Identity CLOSED by owner approval; `_persistence_identity.py` FROZEN (edit only on proven defect); changes uncommitted on branch `nyvora/phase-0-foundation`.**
Upstream cloned, env built, docs structure created. NYVORA identity (ADR-0002) implemented on branch `nyvora/identity-transformation`: `nyvora` command, `NYVORA_HOME`/`~/.nyvora` isolation, conditional NYVORA presentation (banner, CLI help, default skin, prompt identity, process title, README, package description). Canonical full-suite baseline still NOT established (pm prep timeout — see TEST_STATUS.md).

## Current architecture
See architecture/SYSTEM_ARCHITECTURE.md. Summary: NYVORA core (agent loop, tools, gateway, plugins, skills, providers) is the internal foundation. NYVORA layer adds identity/home/presentation via `nyvora_bootstrap.py` + launch-marker-conditional strings; no engine logic forked.

## Existing working features (verified by execution, 2026-12-12)
- NYVORA v1.0.2 source present on disk; Python 3.14.8 venv via uv.
- `nyvora --help/--version`: NYVORA presentation; fresh HOME creates only `~/.nyvora`.
- Constants path set primary in `src/nyvora/core/home.py`; `nyvora.constants` is a compat shim (same callables/state).
- `nyvora --help/--version`: upstream presentation unchanged; fresh HOME creates only `~/.nyvora`.
- New identity tests: 18 passed. Parity+sync+importer verification (2026-12-12): 271 passed, 3 skipped.
- Partial raw slice (Phase 0): 2718 passing / 187 failed — not authoritative (see TEST_STATUS.md).

## Features under development
- Canonical test baseline (chunked runs); classification of the 187 failures.

## Features not yet implemented
- MASTER_ROADMAP Phases 1–6 (memory provenance, provider abstraction, ledger, permissions, specialist runtime).
- Distribution rename (`nyvora-agent` → NYVORA on registry) — deferred; needs its own ADR.
- Remaining foundation bulk in nyvora.constants (reasoning/scratch/node/secure-dir) + nyvora.scope + nyvora.dir_acl migrations.
- NYVORA-owned Desktop/Web/installer branding surfaces.

## Important technical decisions
- ADR-0001: layered product on upstream NYVORA.
- ADR-0002 (2026-12-12): NYVORA is the sole user-facing identity; `nyvora` command; `NYVORA_HOME` data home; NYVORA kept as internal foundation + MIT attribution (`LICENSE`/`NOTICE`).

## Current Git branch and commit
- Upstream base: `750c82d8` (tag v1.0.2). Phase 0 commits: `18affa0f`, `60b63eb6`.
- Identity branch: `nyvora/identity-transformation` (local only, no remote push).

## Latest successful tests
- `tests/test_nyvora_identity.py`: 18 passed (2026-12-12).
- Regression slice (constants/skin/display/banner/flags parity): 116 passed, 3 skipped.
- No complete canonical run yet. Raw Phase-0 slice: 2718 passed / 187 failed (not authoritative).
- Regression lane after env fix (2026-12-13): final 11-file regression (143 tests) — **143 passed, 0 failed, 2 errors (54.18s)**; identity guard 24 passed. See TEST_STATUS.md Run P.

## Known problems
- 187 failures in raw slice, unclassified.
- Canonical runner: pm env prep exceeded 900 s on the identity slice (zero test results) — needs chunked runs.
- Host Python 3.13.5 is incompatible with the lockfile; use .venv (3.14.8).
- (T1) **DONE (regression lane, 2026-12-13):** `pytest-asyncio==1.4.0` (exact version in `pyproject.toml` `[dependency-groups].dev`) installed into `.venv` via `uv pip`; import verified 1.4.0. It was the SOLE cause of all 30 async failures (29 baseline gateway + 1 NEW api_bind; `async def functions are not natively supported`). Zero production code/test/config changes made by the fix lane; no test weakening.
- (T2) **DONE:** all 29 gateway async failures fixed by T1 — classification (a) env/config. Per-file after-fix: discord 2 passed, model_switch 23 passed, vision 28 passed.
- (T3) **DONE:** `tests/gateway/test_normal_runtime_boot.py::test_api_bind_failure_unwinds_control_db_and_reservation` PASS (single + in-file; normal_runtime_boot 2 passed) — same cause as T1.
- (T4) Documented limitation (not active work): Baseline 2E identities unrecoverable (unnamed) vs this run's 2 named errors (`test_web_host_terminal_persistence` x2) — do not claim error identity match; future baselines must capture full `-q` redirect incl. ERROR lines.

- **2026-12-13 Step 3 utils DONE:** verbatim move to `src/nyvora/utils/` (10 py) behind legacy-canonical `_utils_identity` finder + `utils/*.py` shims; `machine_name` landed in `nyvora.core.platform_detect`; 804P/13S/0F reproduced; see TEST_STATUS Run Q.

## Immediate next actions
See NEXT_ACTIONS.md. **2026-12-13: Persistence Identity closed/frozen; regression fixes T1–T3 DONE (env fix only — see Known problems / TEST_STATUS.md Run P). Roadmap Step 2 `agent.redact` is NEXT (not started/current; discovery parked, decision A-vs-B finder pending owner).**

## Links to relevant technical documents
- MASTER_VISION.md · MASTER_ROADMAP.md · NEXT_ACTIONS.md · CURRENT_BLOCKERS.md · TEST_STATUS.md
- architecture/SYSTEM_ARCHITECTURE.md · decisions/ADR-0001.md · handoffs/LATEST_HANDOFF.md
- ../NYVORA_RESUME.md (recovery entrypoint)
- 2026-12-13 Step 2 redact DONE (Option B): 24 files verbatim-moved to src/nyvora/agent/, _redact_identity clone (frozen persistence file untouched), legacy shims dual-registered. 536 slice 532P/4S pre==post; 67-file 1615P/1F (jsonschema-missing env gap, not move-caused); 0 NEW FAILED by name on 11-file scope. See reports/REDACT_MIGRATION.md + REDACT_BASELINE.md. Next roadmap step pending owner.
