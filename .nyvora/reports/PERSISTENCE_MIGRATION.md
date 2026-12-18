# NYVORA Wave 3 — Persistence Migration (Phase 5 record)

## What moved (verbatim `git mv`, content unchanged)
- `persistence/` (183 tracked files incl. `core/io_guard_allowlist.txt`)
  → `src/nyvora/persistence/`
- `persistence_assembly.py` → `src/nyvora/persistence_assembly.py`
- `sqlite_support.py`, `storage_errors.py`, `storage_limits.py`,
  `storage_user_copy.py` → `src/nyvora/` (same top-level filenames)

## Compatibility layer (legacy → native, temporary by design)
- `persistence/__init__.py` (legacy package): extends `__path__` to the
  native dir and execs the native `__init__` in its namespace — every
  `import persistence[.x]` executes the NATIVE files under legacy
  names (single module objects). A meta-path alias finder registers
  each loaded submodule under `nyvora.persistence.*` too, so both
  import orders yield identical objects (proven by probe + suites).
- `persistence_assembly.py`, `sqlite_support.py`, `storage_*.py`
  (legacy): exec the native file; register `nyvora.<name>` alias.
- `src/nyvora/__init__.py`: puts the native parent on sys.path and
  imports `persistence` under the top-level name if unregistered, so
  the moved engine's internal `from persistence import …` resolves
  to the native files even with NO legacy tree present (proven).
- Retirement condition: delete legacy shims only when all consumers/
  patch targets import via `nyvora.persistence*` natively AND the
  standin removal-guard set (v0.27.0) is executed as one change.

## Bridges that remain (documented, out of Wave-3 scope)
`session_rules.*` vocabulary, `nyvora.cli.sqlite_safe_read` tracked
connections, `gateway.runtime_ownership`, lazy `utils` helpers —
all lazy/interface-stable; engine does not delegate storage to them.
`nyvora.constants` calls resolve to native `nyvora.core.home` via
existing shim when src/ present.

## Integration verification (executed)
- Facade integration: `nyvora.core.state.SessionDB` create/append/
  read/close on the moved engine — OK (probe + parity suites).
- Identity: legacy-first and native-first imports return the SAME
  module objects (`persistence.sqlite._holder` is
  `nyvora.persistence.sqlite._holder` == True, both orders).
- `store_schema_version()` == 35 through legacy assembly name.

## Results vs baseline (see PERSISTENCE_BASELINE.md) — ACTUALS
- Engine suite post-move: **3004 passed, 18 skipped, 10 failed,
  1 error (413s)** — identical counts to baseline (3004/18/10/1,
  442s); named failures identical: cron-run sessions ×3 (async
  plugin absent), awaitable handoff, bot-chat archive ×2, wal-lock
  guard ×2 (pass isolated — order/state-sensitive, pre-existing),
  runtime-worker-children, repair-non-destructive failed+error.
- Facade/contracts slice — final clean run (post identity fix):
  **5047 passed, 61 skipped, 2 failed (303s)**, EXIT 1. Both
  failures PRE-EXISTING and UNRELATED to the move: (1) standin
  removal-guard `test_the_stand_in_is_removed_before_its_removal_release_ships`
  (baseline's sole facade failure); (2) aiohttp async test
  (pytest-asyncio absent in this env; documented since Wave 2).
  Baseline facade slice was 4980/57/1 on a SMALLER selection; the
  final run adds nyvora identity/logging suites (+70 tests), so
  counts are not directly comparable — no NEW named failure.
- Identity defect found & fixed during verification: legacy-first
  import split `persistence_assembly` into two objects. Fix:
  alias finder extended to the 5 top-level twins (both directions)
  + audit-hook twin unification. `test_persistence_identity.py`
  3/3 pass standalone and inside the final suite.
- Known pre-existing isolation weakness (NOT Wave-3): in a
  single-process mega-run, `test_logging_parity::
  test_setup_writes_redacted_and_idempotent` fails after the
  standin suite (process-global logging queue leak; passes alone
  and in the final clean selection). Root cause documented in
  PERSISTENCE_INDEPENDENCE_PROOF.md.

## Files changed summary
Moved: 186 files. New shims: 6 legacy files rewritten as compat
shims. Modified: `src/nyvora/__init__.py` (native self-import
gateway). Deleted: nothing. Legacy code retained per authorization.

## Close-out — Persistence Identity (2026-12-13)
- **Persistence Identity CLOSED by owner approval. `_persistence_identity.py` FROZEN** (edit only on proven defect). No CRE in production.
- Fixes: Event wait outside `_OWNERS_LOCK`; O2b paired-lock claim/publish ordering; ALT-A sentinel preservation in `_adopt`; F1–F6 (execute adopt sentinels, forced `sys.modules` completion on non-owner exit, unpublish during waits, `_EarlyFinder`, foreign-load adoption).
- Evidence (verified this session): identity/lifecycle+hardening pytest green (19 hardening incl. 100-thread stress + BCI; T3–T7 pass); identity spot-checks PASS on Python 3.11.17/3.12.15/3.13.5/3.14.8; Cron probe PASS 9/9 both orders; entrypoints `nyvora`/`nyvora-agent`/`nyvora-acp`/`nyvora --help` exit 0; workers canonical/alias identity PASS cwd NYVORA and `/tmp`.
- Regression (11-file evidenced scope, 143 tests, run once post-fix): 30F/113P/2E in 47.57s. Name-diff vs baseline file (37F named/2E unnamed, totals 37F/383P/2E, scope not recoverable): FIXED 8 (logging parity 1 + hardening concurrent/twins/BCI 7); PERSISTENT 29 gateway (discord 2, model-switch 3, vision 24 — async-plugin-related); NEW 1: `tests/gateway/test_normal_runtime_boot.py::test_api_bind_failure_unwinds_control_db_and_reservation` (async def not natively supported — `pytest-asyncio` declared in pyproject dev deps but ABSENT from current `.venv`; same root-cause family as persistent gateway failures). ERRORs: 2 named this run (`test_web_host_terminal_persistence` x2), baseline's 2 unnamed — identity unprovable. Scope counts incomparable (143 vs 422); verdict by names.
- Regression lane DONE (2026-12-13, env fix only): `pytest-asyncio==1.4.0` (exact version in `pyproject.toml` `[dependency-groups].dev`) installed into `.venv` via `uv pip`; import verified 1.4.0. SOLE cause of all 30 async failures (29 baseline gateway + 1 NEW api_bind; `async def functions are not natively supported`). Zero production code/test/config changes made by the fix lane; no test weakening. Per-file after-fix — discord 2 passed, model_switch 23 passed, vision 28 passed, normal_runtime_boot 2 passed (incl. `test_api_bind_failure_unwinds_control_db_and_reservation` PASS single + in-file); classification (a) env/config. Identity guard after env change: 24 passed (identity + lifecycle + hardening); frozen `_persistence_identity.py` untouched. Final 11-file regression (143 tests, run once): **143 passed, 0 failed, 2 errors (54.18s)** → `/tmp/nyvora_regression_after2.txt`; name-diff vs baseline (37F named, totals 37F/383P/2E, scope mismatch 143 vs 422 documented): FIXED 37/37, NEW 0, PERSISTENT 0. Remaining 2 ERRORs named now (`test_web_host_terminal_persistence` x2, teardown `KeyError` auth_required/ui_surface) — pre-existing, identical in prior run; baseline's 2 ERRORs unnamed so identity match unprovable — T4 limitation REMAINS (not active work); future baselines must capture full `-q` redirect incl. ERROR lines.
- Migration roadmap: Step 1 persistence = DONE/CLOSED (identity, frozen); Step 2 `agent.redact` = NEXT (not started/current; discovery parked, decision A-vs-B finder pending owner).

## Addendum — Step 2 redact finder coexistence (2026-12-13)
`src/nyvora/_persistence_identity.py` UNTOUCHED (git diff empty). New
`src/nyvora/_redact_identity.py` (clone, prefix-narrowed) coexists disjointly.
Persistence guard post-move: identity+lifecycle+hardening+logging_parity = 31 passed.
See REDACT_MIGRATION.md.
