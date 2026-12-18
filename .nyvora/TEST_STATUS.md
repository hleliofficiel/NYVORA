# Test Status (honest log — only executed results are recorded here)

## Run A — raw pytest (NOT authoritative)
- Command: `.venv/bin/python -m pytest tests/agent/test_context_compressor.py tests/plugins -q -p no:cacheprovider`
- Python: 3.14.8, commit 750c82d8 (unmodified upstream)
- Result: **187 failed, 2718 passed, 9 skipped, 17 deselected** (193s)
- Failures seen: kanban (events tail, ws idle disconnect, dashboard), irc inbound identity, plugin automation blueprints, xai video plugin.
- Status: unclassified.

## Run B — canonical `scripts/run_tests.sh` on same slice
- Result: **did not complete** within 1200s; killed (exit 124). No pass/fail count obtained.

## Run C — canonical on identity slice (pre-change tree, 2026-12-12)
- Command: `scripts/run_tests.sh tests/test_nyvora.constants.py tests/nyvora.cli/test_skin_engine.py tests/test_display_nyvora_home.py`
- Result: **timed out at 900s during pm environment preparation; zero test results.** NOT a pass. Log: `.nyvora/logs/verify-constants-skin-2026-12-12.log` (in the phase-0 tree).

## Run D — NYVORA identity verification (transformed tree, 2026-12-12)
- Direct pytest (Python 3.14.8, no pm rebuild):
  - `tests/test_nyvora_identity.py` → **18 passed**
  - Regression slice (`test_nyvora.constants.py`, `test_skin_engine.py`, `test_display_nyvora_home.py`, `test_banner_distribution_label.py`, `test_top_level_value_flags_parity.py`) → **116 passed, 3 skipped**
- Live launches verified: `nyvora --help/--version` (NYVORA, fresh HOME → only `~/.nyvora`); `nyvora --help/--version` (upstream unchanged, fresh HOME → only `~/.nyvora`).
- Evidence: `.nyvora/logs/verify-identity-2026-12-12.log`; reports in `.nyvora/reports/`.

## Not yet run
- Full canonical suite on either tree (pm prep timeout outstanding).

## Run E — constants path-set migration (ADR-0003, 2026-12-12)
- Before (HEAD a858a571): parity suite red (module absent); constants slice 100 passed/3 skipped; warn-latch green in isolation.
- After (nyvora.core.home primary + nyvora.constants compat shim): single-process run across parity/state-sync/core/identity + constants + display + warn + banner/flags-parity + skin + retired-guard + subprocess-home + pin/secret-scope + routed-identity + gateway-verbs + oauth-seams → **271 passed, 3 skipped**.
- Known pre-existing failure (unchanged before/after): tests/gateway/test_multiplex_requires_default_profile.py needs pytest-asyncio under direct pytest.
- Evidence: .nyvora/reports/CONSTANTS_MIGRATION.md; tests/nyvora/test_state_sync.py (owner's 8 sync checks).

## Run F — isolated-closure fallback fix (2026-12-12)
- Defect: unconditional `nyvora.core.home` import broke bootstrap-closure stages and the neutral-import guard (5 failures, green before).
- Fix: conditional rebind in `nyvora.constants.py` (core when `src/nyvora` present; original local bodies otherwise) + neutral allowlist entry. Also de-reloaded a state-sync test that leaked core state.
- Result: combined closure+neutral+skin+constants+display+warn+parity+sync+core+identity+guard → **236 passed, 3 skipped**. Live nyvora/nyvora unchanged. See reports/CONSTANTS_FALLBACK_FIX.md.

## Run G — scope migration (2026-12-12)
- Before: parity 4 failed (expected, pre-flip), runtime_scope green.
- After: scope parity + runtime_scope + home parity + state sync + nyvora.constants → **173 passed, 3 skipped**. Isolated stage OK. See reports/SCOPE_MIGRATION.md.

## Run H — dir_acl migration (2026-12-12)
- After: parity + legacy dir_acl/windows + closure + home/scope/state/core + identity + constants + display + warn + retired-guard + neutral → **256 passed, 9 skipped**. Isolated stage OK. See reports/DIR_ACL_MIGRATION.md.

## Run I — constants remainder migration (2026-12-12)
- Moved to src/nyvora/core/{platform,runtime_env,security,reasoning,paths_misc}.py; nyvora.constants conditional rebinds; nothing deleted.
- Combined: **208 passed, 3 skipped**; scratch/secure slice **215 passed, 4 skipped**. See reports/CONSTANTS_REMAINDER_MIGRATION.md.

## Run J — nyvora.bootstrap migration (2026-12-12)
- Before: bootstrap+closure+neutral **89 passed, 9 skipped**.
- After combined ( parity + legacy bootstrap + closure + neutral + scratch + home/scope + constants + runtime_scope + runtime_selection): **313 passed, 13 skipped**. Standalone proof: NYVORA core bootstrap imports/executes with no nyvora.bootstrap present. See reports/BOOTSTRAP_MIGRATION.md.

## Run K — nyvora.timeutil migration (2026-12-12)
- Before (tz slice): **92 passed**. After (parity incl. DST/frozen/native + tz/DST/system-prompt/constants/runtime/compressor + home/scope/state + closure/neutral): **602 passed, 3 skipped**. MCP lifecycle file excluded (missing optional `mcp` dep in this env, pre-existing). See reports/TIME_MIGRATION.md.

## Run L — nyvora.yaml_io migration (2026-12-12)
- Before (yaml suites): **402 passed**. After (parity incl. unsafe tags/duplicates/aliases/unicode + legacy yaml suites + secrecy + constants + home + closure + neutral): **558 passed, 3 skipped**. Standalone NYVORA yaml verified without loading nyvora.yaml_io. See reports/YAML_MIGRATION.md.

## Run M — nyvora.state migration (2026-12-12)
- Before: standin 38 passed + 1 pre-existing removal-guard failure. After combined: **254 passed, 3 skipped, 1 pre-existing failure** (removal guard, unchanged). Standalone NYVORA state verified without loading nyvora.state. See reports/STATE_MIGRATION.md.

## Run N — nyvora.logging_setup migration (2026-12-12)
- Before: 379 passed/4 skipped + 1 pre-existing (async plugin absent). After combined: **536 passed, 7 skipped, 1 pre-existing**. Standalone NYVORA logging verified without loading nyvora.logging_setup. See reports/LOGGING_MIGRATION.md + WAVE_2_COMPLETION.md.

## Run O — Persistence Identity close-out (2026-12-13, verified this session)
- **Persistence Identity CLOSED by owner approval. `_persistence_identity.py` FROZEN** (edit only on proven defect). No CRE in production. Fixes: Event wait outside `_OWNERS_LOCK`; O2b paired-lock claim/publish ordering; ALT-A sentinel preservation in `_adopt`; F1–F6 (execute adopt sentinels, forced `sys.modules` completion on non-owner exit, unpublish during waits, `_EarlyFinder`, foreign-load adoption).
- Evidence: identity lifecycle+hardening pytest green (19 hardening incl. 100-thread stress + BCI; T3–T7 pass); identity spot-checks PASS on Python 3.11.17/3.12.15/3.13.5/3.14.8; Cron probe PASS 9/9 both orders; entrypoints `nyvora`/`nyvora-agent`/`nyvora-acp`/`nyvora --help` exit 0; workers canonical/alias identity PASS cwd NYVORA and `/tmp`.
- Regression (11-file evidenced scope, 143 tests, run once post-fix): **30F/113P/2E in 47.57s**. Name-diff vs baseline file (37F named/2E unnamed, totals 37F/383P/2E, scope not recoverable): FIXED 8 (logging parity 1 + hardening concurrent/twins/BCI 7); PERSISTENT 29 gateway (discord 2, model-switch 3, vision 24 — async-plugin-related); NEW 1: `tests/gateway/test_normal_runtime_boot.py::test_api_bind_failure_unwinds_control_db_and_reservation` (async def not natively supported — `pytest-asyncio` declared in pyproject dev deps but ABSENT from current `.venv`; same root-cause family as persistent gateway failures).
- ERRORs: 2 named this run (`test_web_host_terminal_persistence` x2); baseline's 2 unnamed — identity unprovable (T4). Scope counts incomparable (143 vs 422); verdict by names.
- **T1–T3 then resolved by env fix (2026-12-13, see Run P):** `pytest-asyncio==1.4.0` was missing from `.venv`; installing it fixed all 30 async failures (29 gateway + 1 api_bind). **T4 (documented limitation, not active work):** future baselines must capture full `-q` redirect incl. ERROR lines — do not claim error identity match.

## Run P — regression env fix + final 11-file regression (2026-12-13)
- **Env fix (T1):** `pytest-asyncio==1.4.0` (exact version declared in `pyproject.toml` `[dependency-groups].dev`) installed into `.venv` via `uv pip`; import verified 1.4.0. SOLE cause of all 30 async failures (29 baseline gateway + 1 NEW api_bind): `async def functions are not natively supported`. Zero production code/test/config changes made by the fix lane; no test weakening.
- **Per-file after-fix (classification: all (a) env/config):** discord **2 passed**; model_switch **23 passed**; vision **28 passed**; normal_runtime_boot **2 passed** (incl. `test_api_bind_failure_unwinds_control_db_and_reservation` PASS single + in-file).
- **Identity guard after env change:** **24 passed** (identity + lifecycle + hardening); frozen `_persistence_identity.py` untouched.
- **Final 11-file regression (143 tests, run once):** **143 passed, 0 failed, 2 errors (54.18s)** → `/tmp/nyvora_regression_after2.txt`. Name-diff vs baseline (37F named; totals 37F/383P/2E; scope mismatch 143 vs 422 documented): **FIXED 37/37 baseline FAILED by name; NEW 0; PERSISTENT 0.**
- **Remaining 2 ERRORs named now:** `test_web_host_terminal_persistence` x2 (teardown `KeyError` auth_required/ui_surface) — pre-existing, identical in prior run; baseline's 2 ERRORs unnamed so identity match unprovable (**T4 limitation REMAINS**, not active work).
- **Minor env note:** `pytest-asyncio` emits a non-failing `PytestDeprecationWarning` re `asyncio_default_fixture_loop_scope`; left as-is (no config invented).
- 2026-12-13 redact post-move: 536 slice 532P/4S/0F (== baseline); 67-file 1615P/1F (jsonschema absent from .venv — validate_output degrade; pre-existing, not move-caused); persistence guard 31P; 11-file 142P/1F-known-order-sensitive/0E (0 NEW FAILED by name; 2E baseline unnamed T4).

## Run Q — utils migration (Step 3) (2026-12-13)
- Baseline slice (32 files: tests/utils/ 22 + 10 utils-focused): **804 passed, 13 skipped, 0 failed** before AND after move (exact reproduction; warnings 22→31, +9 = new utils legacy-name DeprecationWarnings, expected).
- Identity probes (fresh subprocesses, both orders, cwd NYVORA and /tmp): all 10 modules `utils.* is nyvora.utils.*` True; patch probe `patch("utils.url_safety.is_safe_url")` visible via nyvora spelling True.
- Concurrent barrier 2/10/100 mixed spellings: single id per logical module; synthetic exec-counter probe: **1 execution** at each N.
- Persistence guards: **24 passed** (test_persistence_identity* x3 files). Redact identity probe only (other lane): `agent.redact is nyvora.agent.redact` True — full redact suite NOT run (owned by redact lane).
- Cross-version spot probe (PYTHONPATH borrow of repo+src, nyvora.yaml_io stubbed for stdlib-only deps): Python 3.11.17/3.12.15/3.13.5 ALL_SAME True (7 modules).
- 11-file regression (143 tests): **142 passed, 1 failed, 0 errors** — sole failure `test_logging_parity::test_setup_writes_redacted_and_idempotent` (mega-run-only isolation flake documented in PROGRESS; passes alone 1 passed). Name-diff vs baseline (37F/383P/2E): NEW 0, PERSISTENT 1 (that test, baseline-listed). VERDICT PASS (0 new) via /tmp/regression_compare.py.
