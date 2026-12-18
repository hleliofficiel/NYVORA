# Time Migration Report (ADR-0003 wave 2, unit 6 — 2026-12-12)

Scope per owner approval: `nyvora.timeutil` only. No yaml/state/logging,
no utils, no deletions, no push.

## Changed files
- Created: `src/nyvora/core/time.py` (181 lines) — real NYVORA
  implementation (faithful move; only the docstring/header adapted).
- Modified: `nyvora.timeutil.py` — original bodies kept + conditional
  rebind tail (core primary when `src/nyvora/` present; same cache
  dict/lock/`datetime` class objects; isolated stages unchanged).
- Created: `tests/nyvora/test_time_parity.py` (9 tests).
- Docs: `.nyvora/PROGRESS.md` (analysis + ledger), this report,
  TEST_STATUS Run K.

## Dependency graph (measured pre-move)
- Direct importers: 71 files (`now` 23, `safe_strftime` 15,
  `get_timezone` 11, `deadline_clock` 7, `get_timezone_name` 2,
  `_tz_cache` reads 2).
- Module imports: stdlib only + `nyvora.constants.get_config_path`
  (now `nyvora.core.home.get_config_path` — migrated unit 1).
- Lazy bridges (documented, retired with their owners):
  1. `agent.secret_scope.is_multiplex_active` — env-vs-config precedence
     under multiplex; guarded: standalone tree ⇒ never multiplexed.
  2. `nyvora.cli.config_effective.load_user_config_effective`
     (fallback `config_backend.read_config_doc`) — profile config read.
- Frozen-clock seam: tests patch `nyvora.timeutil.datetime`; core `now()`
  resolves the class through the compat module (`_datetime_class`), so
  the single seam freezes both names. Verified explicitly.

## Behavior preserved
Timezone resolution order, invalid-zone fallback, per-profile cache
identity, thread-safe publish, suspend-inclusive deadline clock
selection, surrogate-safe strftime — all moved verbatim; no semantic
change intended or observed.

## Tests (executed; same selection before/after where compared)
- BEFORE (tz slice: cron timezone + DST + system prompt):
  **92 passed**.
- AFTER (time parity incl. DST spring/fall, invalid zone, env win,
  frozen seam, deadline monotonicity, reset re-resolution, native-only
  import + cron tz + DST + system prompt + constants + runtime_scope +
  context_compressor (fake_clock consumer) + home parity + state sync
  + closure + neutral): **602 passed, 3 skipped**.
- Excluded with reason: `tests/tools/mcp/test_mcp_stdio_lifecycle.py`
  fails collection in this env (`mcp` package absent) — pre-existing
  environment limitation, unrelated to this change; rerun it in the
  canonical lane.
- Standalone proof: isolated dir with only nyvora core files imports
  and runs `now()` with `nyvora.timeutil` never loaded (the multiplex
  bridge guard was found by this proof and added).

## Remaining NYVORA dependencies for time
1. `agent.secret_scope.is_multiplex_active` (lazy bridge, guarded).
2. `nyvora.cli.config_effective` / `config_backend` (lazy config read).
3. Legacy name surface via shim (71 importers) until rewired.
No other coupling: cache, lock, clock selection, formatting are NYVORA's.
