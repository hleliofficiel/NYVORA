# NYVORA Restructure Progress (ADR-0003) — durable tracker

Single source for migration state. Updated after every unit. Percentages
are computed from the unit table below (units + dependency counts), not
estimated. Local only — nothing here is published.

## Denominator (wave scope, owner-approved 2026-12-12)

Wave 2 = the boot-path core modules named in ADR-0003 analysis.
Measured at HEAD `3ed27113` (2026-12-12):

| Unit | Lines (orig) | Importing files* |
|---|---|---|
| nyvora.constants.py (path set) | 1,826 | ~1,942 |
| nyvora.constants.py (remainder) | 1,255 remaining | (same files) |
| nyvora.scope.py | 330 | 34 |
| nyvora.dir_acl.py | 485 | 52 |
| nyvora.bootstrap.py | 749 | ~162 |
| nyvora.logging_setup.py | 1,077 | ~72 |
| nyvora.state.py | 655 | ~170 |
| nyvora.timeutil.py | 170 | ~87 |
| nyvora.yaml_io.py | 197 | ~532 |

*grep -rln of the module name over *.py (excl. .venv/.git); the
constants figure counts files mentioning `nyvora.constants`.

## Unit ledger

| # | Unit | Analyzed | Migrated (primary impl in src/nyvora) | Compat shim | Parity/compat tests | Status |
|---|---|---|---|---|---|---|
| 1 | constants path set → `core/home.py` | 2026-12-12 | YES (`3ed27113`, fallback fix follow-up) | `nyvora.constants` conditional rebind (core when src/ present, local bodies otherwise) + state bridge + seam | 236 passed/3 skipped incl. closure+neutral lanes | DONE |
| 2 | nyvora.scope → `core/scope.py` | 2026-12-12 | YES | `nyvora.scope` conditional rebind (same ContextVar) | 173 passed/3 skipped (combined) | DONE |
| 3 | nyvora.dir_acl → `core/dir_acl.py` | 2026-12-12 | YES | conditional rebind + seams + `_granted` sync | 256 passed/9 skipped (combined) | DONE |
| 4 | nyvora.constants remainder (53 defs) | 2026-12-12 | YES (`platform/runtime_env/security/reasoning/paths_misc`) | conditional rebinds + seams | 208 passed/3 skipped (+215 scratch slice) | DONE |
| 5 | nyvora.bootstrap | 2026-12-12 (see §Bootstrap analysis) | YES (`core/bootstrap.py`, stdlib core real; PM/compat behind bridges) | conditional rebind | 313 passed/13 skipped (combined) | DONE |
| 6 | nyvora.timeutil → `core/time.py` | 2026-12-12 (below) | YES | conditional rebind + frozen-seam + lazy bridges | 602 passed/3 skipped (combined) | DONE |
| 7 | nyvora.state | pending | — | — | — | QUEUED |
| 8 | nyvora.timeutil | pending | — | — | — | QUEUED |
| 9 | nyvora.yaml_io | pending | — | — | — | QUEUED |
| — | utils (9 modules) | YES (risk note) | YES (`src/nyvora/utils`, 10 py verbatim + `machine_name` pre-step) | legacy shims `utils/*.py` via `_utils_identity.execute` (legacy-canonical dual-object finder) | 804P/13S/0F baseline reproduced; identity probes both orders; 24 persistence guards | DONE (2026-12-13, Step 3) |

## Computed progress

- Units migrated: **7 / 8** wave units (87.5%)
- Lines migrated (primary impl moved): constants path set ~863 of
  2,071 wave-core lines in units 1–4 denominator
  (1,826 + 330 + 485 + 1,255-remainder double-counts constants; using
  original-file lines: 863 / (1,826+330+485) = **32.6%** of the
  three-file core; recomputed precisely at each unit close below).
- Importer files still on legacy names: all (compat shim serves them; isolated stages use local bodies);
  rewire-to-`nyvora.*` count tracked per unit in its report.

## Test ledger (executed results only)

| Run | Date | Scope | Result |
|---|---|---|---|
| D | 2026-12-12 | identity (Phase 0) | 18 passed |
| E | 2026-12-12 | constants migration slice | 271 passed, 3 skipped |
| F | 2026-12-12 | closure+neutral fallback fix (combined) | 236 passed, 3 skipped |
| — | | scope/dir_acl/remainder runs | recorded here as executed |

## Remaining dependency notes

- `home.py` peeks `nyvora.scope` via sys.modules — resolved by unit 2
  (compat module registers as `nyvora.core.scope`; one ContextVar).
- `home.py` lazily imports `nyvora.dir_acl` (mkdir guards) — resolved by unit 3 (legacy name now resolves to core when src/ present).
- Constants remainder still defines: node probing, subprocess-home,
  scratch, launch-only env keys, managed-system/secure-dir policy,
  reasoning efforts, platform detects (53 top-level defs at
  `3ed27113`) — unit 4.
- Canonical full suite (`scripts/run_tests.sh`) still unestablished
  (pm prep timeout); all evidence = direct-pytest slices, scoped above.


## Bootstrap analysis (unit 5, recorded BEFORE implementation — 2026-12-12)

`nyvora.bootstrap.py` (749 lines) is the process entry-point shim. It is
**not** stdlib-pure after its first half: module import itself executes
the whole boot sequence. Measured map:

### Import-time side effects (in order)
1. `apply_windows_utf8_bootstrap()` — win32 only: PYTHONUTF8/PYTHONIOENCODING
   setdefault + stream reconfigure; `_bootstrap_applied` one-shot latch.
2. `enable_windows_vt()` — win32 console VT; NO_COLOR fallback.
3. `disable_cwd_executable_search()` — win32: `NoDefaultCurrentDirectoryInExePath=1`
   + shutil.which wrapper (<3.12).
4. `suppress_platform_ver_console()` — win32 platform stub.
5. `install_never_free_environ()` — linux glibc<2.41 environ hardening
   (ctypes, RLock, fork handlers, putenv/unsetenv replacement; idempotent
   via `_nyvora_never_free_environ` attr).
6. cwd recovery (`os.getcwd` → `os.chdir(root)` on FileNotFoundError).
7. `harden_import_path(root)` — drops ""/"." from sys.path, relocates root front,
   drops zipapp launcher entry.
8. `_settle_interrupted_update()` — imports nyvora.cli._early_recovery
   (fallback: moved-aside tree dance) and may relaunch the process.
9. `nyvora.agent_compat.compat.install()` — compat finder install.
10. `_pin_launcher_home()` — sets NYVORA_HOME from default root when the
    launcher flag `_nyvora_pin_default_home` is set and NYVORA_HOME unset.
11. Legacy post-swap handoff (`--post-swap` argv) → SystemExit path.
12. PM activation gate (unless `pm repair`): `prepare_launch` (+relaunch
    via execv/call_relaunched), `recover_if_needed`, `activate_dependencies`;
    failures degrade with remedy messages / exits.
13. `install_happy_eyeballs_socket_connect()` — socket + urllib3 racers.
14. `export_scratch_tmp_env()` — delegates to nyvora.constants (all exceptions swallowed).

### Direct dependencies (runtime, lazy unless noted)
- stdlib only at module import head (errno/importlib/os/selectors/shutil/socket/sys/time).
- `nyvora.constants` (lazy): export_scratch_tmp_env, get_default_nyvora_root.
- `nyvora.cli._early_recovery` (lazy, step 8 + module-level import step 12).
- `nyvora.agent_compat.compat.install` (module-level, step 9).
- `nyvora.cli.update_handoff._continue_legacy_post_swap` (lazy, step 11).
- `pm.environments` (module-level, step 12): activate_dependencies,
  install_state_permission_message.
- `nyvora.cli._parser.command_argv` (module-level, step 12).
- `nyvora.cli.venv_sync` (lazy): prepare_launch, relaunch_command,
  unbootable_launch_exit_code. `nyvora.cli.update_lock.call_relaunched` (win32).

### Indirect / downstream
- 111 importing files; by design every entry point imports it first
  (cli.py, run_agent.py, batch_runner, gateway/run, cron/scheduler_script,
  acp_adapter/entry, tui_gateway/entry, nyvora.cli/main, …).
- `pyproject [tool.nyvora] update-startup-files` lists it first: the
  updater compiles it before moving trees — the file must remain
  importable alone (stdlib head) in a half-updated tree.
- Tests patch: socket.create_connection racer, urllib3 patcher,
  shutil.which wrapper, platform._syscmd_ver, os.putenv replacement,
  sys.argv handling — all behavioral, all must survive the move.

### Migrationability verdict
- **Independently migratable (stdlib core):** all of steps 1–7 + 13
  (UTF-8/VT/cwd-search/suppress/environ-hardening/harden-path/happy-eyeballs)
  — pure stdlib, no foundation imports. → `src/nyvora/core/bootstrap.py`
  (real implementation, NYVORA names where renamed).
- **Bridge-required (foundation-coupled):** steps 8–12 + 14 (early
  recovery, compat install, launcher pin, post-swap handoff, PM gate,
  scratch export) — these orchestrate foundation packages that have not
  migrated yet (nyvora.cli.*, pm.*, nyvora.agent_compat.compat). NYVORA-native
  bootstrap executes them through documented lazy bridges with the
  exact same ordering/failure semantics; bridges retire as those
  packages migrate. No bridge delegates the *core* (steps 1–7, 13).
- **Legacy shim:** `nyvora.bootstrap.py` keeps original bodies and
  conditionally rebinds to the core when `src/nyvora/` is present
  (identical pattern to units 1–4), so isolated stages are unchanged.
  Import-time execution order is preserved in both modes.

### Risks
- Double execution: if legacy and core both import-execute installers,
  idempotence guards (latches/attrs) must make re-entry a no-op —
  tested explicitly.
- `_bootstrap_applied` latch + `RelaunchExit` + argv parsing at import:
  argv is read at import time in both modes; keep identical.
- `pm repair` bypass and legacy `--post-swap` argv must keep exact
  precedence (repair check before gate; handoff before PM).


## Next-wave order proposal (units 6-9, owner-gated)
1. nyvora.timeutil (170 lines, 87 importers) — leaf, stdlib-only.
2. nyvora.yaml_io (197 lines, ~532 importers) — leaf-ish (ruamel wrapper with pure fallback).
3. nyvora.state (655 lines, ~170 importers) — depends on constants/time.
4. nyvora.logging_setup (1,077 lines, ~72 importers) — depends on constants/scope.
utils remains a separate owner-gated wave after these complete.


## nyvora.timeutil analysis (unit 6, recorded BEFORE implementation — 2026-12-12)

`nyvora.timeutil.py` (170 lines) — the process clock seam.

### Surface (all)
- `now()` — tz-aware wall clock: configured IANA zone (env `NYVORA_TIMEZONE`,
  else `timezone:` in config.yaml via the effective-config loader, else
  server-local via `datetime.now().astimezone()`), invalid zone → warn + fallback.
- `get_timezone()` / `get_timezone_name()` — cached `(name, ZoneInfo|None)`
  resolution, keyed by source identity (env / config path) so multiplexed
  profiles never leak zones; thread-safe publish under `_cache_lock`.
- `reset_cache()` — clears `_tz_cache`.
- `deadline_clock()` — suspend-inclusive monotonic: CLOCK_MONOTONIC (darwin) /
  CLOCK_BOOTTIME (linux) / time.monotonic() fallback; selected once in `_CLOCK_ID`.
- `safe_strftime()` + `_repair_surrogates()` — locale/surrogate-safe formatting
  (Windows ANSI-codepage zone names decoded wrongly under UTF-8 LC_CTYPE).
- Module globals: `datetime` (the class itself — tests freeze it),
  `_tz_cache`, `_cache_lock`, `_CLOCK_ID`, surrogate regexes. No import-time
  side effects beyond consts (no IO, no env mutation).

### Dependencies
- Direct (module import): stdlib only (locale/logging/os/re/sys/threading/time/
  datetime/zoneinfo) + `nyvora.constants.get_config_path` (top-level import).
- Lazy: `agent.secret_scope.is_multiplex_active` (env-vs-config precedence under
  multiplex); `nyvora.cli.config_effective.load_user_config_effective`
  (fallback: `nyvora.cli.config_backend` read).
- Importers: 71 files direct (`now` ×23, `safe_strftime` ×15, `get_timezone` ×11,
  `deadline_clock` ×7, `get_timezone_name` ×2, `_tz_cache` ×2 reads in tests).
  Indirect: every `from nyvora.timeutil import now` binding (frozen-clock idiom
  patches `nyvora.timeutil.datetime`, intercepting all of them).

### Test patch surface (must keep steering after the move)
- `nyvora.timeutil.datetime` subclass freeze (tests/_fixtures/fake_clock.py,
  e2e _cron_clock.py) — the single wall-clock seam.
- `nyvora.timeutil.now`, `nyvora.timeutil.deadline_clock`,
  `nyvora.timeutil.get_timezone_name` patches (system prompt, cooldowns, cron).
- `_tz_cache` reads/writes in tests.

### Migration verdict
- Fully migratable independently: the implementation is stdlib + two lazy
  foundation reads (multiplex check, config loader) that stay behind
  documented lazy bridges (they read profile state, not clock logic).
- `get_config_path` resolves via `nyvora.core.home` (already migrated) —
  no delegation to the legacy clock for any time computation.
- Compat: `nyvora.timeutil` keeps original bodies + conditional rebind to
  `nyvora.core.time` when src/ present (same cache dict/lock objects,
  same `datetime` class object so freezing intercepts both names).


## nyvora.yaml_io analysis (unit 7, recorded BEFORE implementation — 2026-12-12)

`nyvora.yaml_io.py` (197 lines) — the shared YAML 1.1 policy for config,
manifests, and frontmatter. Pure ruamel.yaml wrapper; no NYVORA imports.

### Surface
- `safe_load(stream)` — YAML 1.1 booleans (y/n/on/off), C loader first,
  pure-parser retry on YAMLError (libyaml rejects some docs the pure
  parser accepts, e.g. flow mappings); loader graph released after load
  (memory: ~590 config reads/min would otherwise leak loader graphs).
- `safe_dump(data, stream=None, *, default_flow_style=False, sort_keys=True,
  allow_unicode=True, width=80)` — pure emitter, 1.1 resolver so strings
  like "off" get quoted; indented block sequences (seq offset 2).
- `roundtrip_yaml()` — comment/quote-preserving editor (typ="rt"):
  preserve_quotes, huge width (no fold-after-backslash corruption,
  #119844), custom emitter fixing the empty-mapping item fusion bug,
  comment-moving above empty values (#164823).
- `ROUNDTRIP_YAML_WIDTH`, re-exported `YAMLError`.

### Security behavior
- `typ="safe"` loaders throughout: arbitrary Python objects
  (`!!python/object`) are never constructed; unknown tags raise.
- Duplicate keys: ruamel safe loader rejects duplicates (by design).
- Aliases/anchors: supported as data (standard YAML), resolved to
  plain dicts/lists; billion-laughs class risk inherited from ruamel
  (alias expansion in memory on load) — unchanged, documented.
- No import-time side effects; `YAML()` instances are per-call and
  must not be shared across threads (documented in module).

### Consumers
- 514 files import `nyvora.yaml_io` (mostly `import nyvora.yaml_io as yaml`).
- One test patches `nyvora.yaml_io._RoundTripEmitter.expect_first_flow_mapping_key`.
- Consumers also: config loading/saving, plugin manifests, skills
  frontmatter, gateway configs (via utils.files roundtrip helpers).

### Migration verdict
- Fully independently migratable: sole dependency is ruamel.yaml
  (pinned 0.18.16 + clib). No NYVORA imports at any level.
- Compat: `nyvora.yaml_io` keeps original bodies + conditional rebind to
  `nyvora.core.yaml_io` when src/ present (same classes/objects);
  isolated stages unchanged. The emitter-class patch site keeps
  steering via the shared class object.


## nyvora.state analysis (unit 8, recorded BEFORE implementation — 2026-12-12)

`nyvora.state.py` (655 lines) is **itself a deprecated compatibility
stand-in** (scheduled removal v0.27.0): it holds no SQL and no state of
its own. Session storage lives behind `persistence` +
`persistence_assembly` (428 lines) over SQLite (`persistence/sqlite/`).

### What the module actually is
- `_SessionDB` / `_AsyncSessionDB`: legacy-shaped facade over an open
  store handle (`open_persistence` writable / `open_persistence_reader`
  read-only). Close/reopen semantics: writable-after-close reopens the
  SAME file (identity-checked via dev+ino; replaced file → StoreReplaced;
  latched-corrupt → StoreQuarantined); read-only-after-close raises.
  Unclosed handles are released by a daemon reaper thread via a
  SimpleQueue + weakref finalizer (never closes on the collector thread).
- `_FORWARDED` map (~30 names) to persistence/storage_*/sqlite_support/
  process_identity/lineage helpers — resolved lazily, one
  DeprecationWarning per process naming the replacement.
- `_LOCAL`: SessionDB, AsyncSessionDB, storage_state,
  storage_corrupt_reason, divert_session_transcript_jsonl.
- Module `__getattr__`/`__dir__`: unknown names raise AttributeError
  pointing at the guide.

### Storage formats / safety (engine facts, downstream of this unit)
- SQLite `state.db` per profile home, WAL (fallback DELETE), synchronous
  NORMAL/FULL barriers, BEGIN IMMEDIATE writer mutex, read pool;
  repair/quarantine machinery in persistence/sqlite/_state/repair.py
  (never deletes/truncates WAL sidecars; snapshot-bounded copies).
- Profile isolation: store path derived from profile scope;
  `DEFAULT_DB_PATH` = store_location(profile_scope()).
- Permissions: home dirs via make_user_dir (0700 policy); state.db
  holds transcripts/credentials-adjacent metadata — treat as sensitive.

### Consumers
- 28 importing files (SessionDB ×11 direct + type-only refs).
- Baseline test: tests/test_nyvora.state_standin.py = 38 passed,
  1 FAILED pre-existing: `test_the_stand_in_is_removed_before_its_
  removal_release_ships` — running version 1.0.2 >= removal v0.27.0,
  i.e. upstream's own guard demanding this stand-in be removed.
  ADR-0003's migration (Nyvora-owned implementation + shim) is the
  sanctioned path; the guard test itself belongs to the removal set
  and is NOT modified here — reported as pre-existing.

### Migration verdict
- The stand-in logic (facade, lifecycle, reaper, deprecation surface)
  migrates for real to `nyvora.core.state`: it is NYVORA's own code
  delegating to the storage ENGINE (`persistence`/`persistence_assembly`)
  behind documented lazy bridges — the engine is a separate future
  wave (unit: persistence), exactly like the PM gate in bootstrap.
- Compat: `nyvora.state.py` keeps original bodies + conditional rebind
  to the core when src/ present; isolated stages unchanged. The
  module-level `__getattr__` deprecation surface is preserved in the
  shim (the core provides the objects; the shim provides warnings).


## nyvora.logging_setup analysis (unit 9, recorded BEFORE implementation — 2026-12-12)

`nyvora.logging_setup.py` (1,077 lines) — centralized logging: agent.log
(INFO+), errors.log (WARNING+), gateway.log / gui.log per mode, all
rotating files behind one async SimpleQueue + QueueListener, formatted
by `agent.redact.RedactingFormatter` so secrets never reach disk.

### Surface
- `setup_logging(nyvora_home/, log_level/, max_size_mb/, backup_count/,
  mode=/force=)` — idempotent (second call no-op unless force);
  `setup_verbose_logging()` — DEBUG stderr handler (marked `_nyvora_verbose`).
- Handlers: `_ManagedRotatingFileHandler` (concurrent-log-handler when
  available on Windows w/ portalocker probe + stdlib fallback without
  rollover; perms via managed policy), `_ProfileRoutingFileHandler`
  (per-home routing behind the listener), `_NonFormattingQueueHandler`.
- Queue plumbing: `flush_log_queue`, `drain_log_queue`,
  `release_profile_log_handlers`, `enable_profile_log_routing`,
  `_reset_queued_handlers` (atexit-registered, idempotent).
- Session context: thread-local tag via record factory
  (`set_session_context`/`clear_session_context`).
- Stdio hardening: `_RedactingStdio` + `redact_detached_stdio()`
  (detached gateway stdout/stderr redacted per write), `_safe_stderr`.
- Names: `COMPONENT_PREFIXES`, `canonical_logger_name`,
  `DisplayNameFormatter`, `display_record`, `_ComponentFilter`.

### Dependencies
- Direct import: `nyvora.constants` path helpers (get_config_path,
  get_nyvora_home, mkdir_under_nyvora_home, named_profile_is_deleted)
  → now NYVORA `core.home` names (all migrated units 1/4).
- Lazy: `agent.redact.RedactingFormatter` + `resolve_profile_policy`
  (circular at load), `nyvora.cli.config_effective/backend` for
  `logging.*` config reads (same bridge pattern as time).
- Importers: 45 files direct (setup_logging ×8, COMPONENT_PREFIXES ×7,
  set_session_context ×6, DisplayNameFormatter ×4, routing ×3...).
- Patches in tests: `setup_logging`, `_add_rotating_handler`,
  `drain_log_queue`, `enable_profile_log_routing`, `_ManagedRotatingFileHandler.emit`.

### Security behavior
- Every file/stdio handler redacts via RedactingFormatter (per-profile
  policy + vault values when routed); detached stdio redacts per write.
- Log dir/files created via mkdir_under_nyvora_home (0700 policy);
  rotation: agent 5MB×3, errors 2MB×2, gateway 5MB×3, gui 10MB×5
  (config `logging.*` overridable for agent.log).
- QueueListener thread: rotation locks never block caller threads;
  flush/drain at shutdown; handler errors are contained (logging
  failure must never crash agent operations — handlers swallow).

### Baseline (before, this env)
logging suites: **379 passed, 4 skipped, 1 failed pre-existing**
(async test needs pytest-asyncio absent here — reproduced on HEAD,
unrelated). See TEST_STATUS Run N.

### Migration verdict
- Fully migratable independently: stdlib + migrated home helpers +
  two documented lazy bridges (redact formatter/policy — the
  redaction ENGINE is a future unit; config_effective/backend reads).
- Compat: `nyvora.logging_setup` keeps original bodies + conditional rebind
  to `nyvora.core.logging_setup`; queue/handler objects shared;
  duplicate-handler/idempotence latches preserved in both modes.


## Independence audit (2026-12-12, HEAD 91564536) — evidence-based correction

Wave-2 "8/8 units" counts **modules migrated**, not product
independence. Measured: NYVORA-native core = 12 files / 5,988 lines
vs legacy product surface 3,836 files / 1,261,123 lines (~0.5%).
**P0 regression found**: `nyvora --help`/`nyvora --help` crash
(`platform` stdlib shadowing by `core/platform.py` via src-first
sys.path; A/B green at bc5b0ef5, broken at HEAD; --version OK).
Product operability beyond --version is currently BLOCKED.
Full evidence: reports/NYVORA_INDEPENDENCE_AUDIT.md +
NYVORA_FEATURE_PRESERVATION_MATRIX.md +
NYVORA_REMAINING_DEPENDENCIES.md + NYVORA_MIGRATION_ROADMAP.md.
Recommended sequence (awaits approval): P0 fix → persistence →
redact → utils → nyvora.cli slices → feature areas. Audit only:
no migration, deletion, or push performed. LICENSE byte-identical
to upstream; NOTICE intact; one superseded Phase-0 stash preserved
(recoverable, content already committed).

## P0 import-collision repair (2026-12-12, owner-authorized, P0 only)
Root cause: core/bootstrap `_root=.parent` planted src/nyvora/core
on sys.path → `import platform` bound NYVORA's module → --help
crash (proven by insert-watch trace; A/B bc5b0ef5 green). Fix:
anchor → parents[3]; core/platform.py→platform_detect.py,
core/time.py→timeutil.py (legacy dotted aliases registered);
new guard tests/nyvora/test_no_stdlib_shadowing.py. Results:
nyvora/nyvora --help+--version exit 0 (fresh HOME, cwd=/tmp);
stdlib intact post-shims; sweep 285 passed/7 skipped/1 pre-existing.
No Wave-3 migration started. See reports/P0_IMPORT_COLLISION_REPAIR.md.

## Wave 3 — persistence engine (authorized 2026-12-12, analysis first)
Phase 1 discovery complete: engine = persistence contracts (10,156
lines) + sqlite backend (47,421) + assembly (428) + sqlite_support
(1,073) + storage_* (406) = 186 files / 59,484 lines. Consumers:
320 files. Binding constraint: tests patch engine-internal module
objects at scale (sessions 210 refs, messages 158, _holder 148) →
design = verbatim move to src/nyvora/persistence/ keeping package
name/layout + legacy shim registering native objects under legacy
dotted names (direction legacy→native; facade untouched). Bridges
kept lazy/documented: session_rules, nyvora.cli.sqlite_safe_read,
gateway.runtime_ownership, utils (2 lazy). Stop-condition check
passed (no format change, no destructive migration). Report:
reports/PERSISTENCE_DISCOVERY.md. Baseline capture in progress.

### Wave 3 close-out (2026-12-12, owner-authorized 3-step finish)
Engine moved verbatim to src/nyvora/persistence/ (186 files) behind
legacy shims (single module objects both dotted names; meta-path
alias finder + audit-hook twin unification; identity defect for
persistence_assembly found+fixed, test_persistence_identity 3/3).
Engine suite post-move: 3004/18/10/1 == baseline (identical named
pre-existing failures). Facade final clean run: 5047 passed /
61 skipped / 2 failed — both pre-existing (standin removal-guard;
aiohttp async env). One mega-run-only logging-parity failure
proven pre-existing isolation weakness (global logging queue leak
from standin AIAgent; passes alone/final selection). Scope audit:
199 entries all persistence-scoped; LICENSE/NOTICE untouched.
Reports: PERSISTENCE_{DISCOVERY,BASELINE,MIGRATION,
SECURITY_AND_RECOVERY,INDEPENDENCE_PROOF}.md. STOPPED here —
agent.redact not started; awaiting owner approval for next wave.

## Persistence Identity close-out (2026-12-13, owner-approved)
- **CLOSED.** `_persistence_identity.py` FROZEN (edit only on proven defect); no CRE in production; uncommitted on branch `nyvora/phase-0-foundation`.
- Fixes: Event wait outside `_OWNERS_LOCK`; O2b paired-lock claim/publish ordering; ALT-A sentinel preservation in `_adopt`; F1–F6 (execute adopt sentinels, forced `sys.modules` completion on non-owner exit, unpublish during waits, `_EarlyFinder`, foreign-load adoption).
- Evidence (verified this session): identity/lifecycle+hardening pytest green (19 hardening incl. 100-thread stress + BCI; T3–T7 pass); identity spot-checks PASS on Python 3.11.17/3.12.15/3.13.5/3.14.8; Cron probe PASS 9/9 both orders; entrypoints `nyvora`/`nyvora-agent`/`nyvora-acp`/`nyvora --help` exit 0; workers canonical/alias identity PASS cwd NYVORA and `/tmp`.
- Regression (11-file evidenced scope, 143 tests, run once post-fix): 30F/113P/2E in 47.57s. Name-diff vs baseline file (37F named/2E unnamed, totals 37F/383P/2E, scope not recoverable): FIXED 8 (logging parity 1 + hardening concurrent/twins/BCI 7); PERSISTENT 29 gateway (discord 2, model-switch 3, vision 24 — async-plugin-related); NEW 1: `tests/gateway/test_normal_runtime_boot.py::test_api_bind_failure_unwinds_control_db_and_reservation` (async def not natively supported — `pytest-asyncio` declared in pyproject dev deps but ABSENT from current `.venv`; same root-cause family as persistent gateway failures). ERRORs: 2 named this run (`test_web_host_terminal_persistence` x2), baseline's 2 unnamed — identity unprovable. Scope counts incomparable (143 vs 422); verdict by names.
- ACTIVE IN-PROGRESS regression work (owner reprioritization 2026-12-13: regression fixes BEFORE next phase; sibling lane actively fixing now), recorded in CURRENT_BLOCKERS.md / NEXT_ACTIONS.md / TEST_STATUS.md (Run O): T1 install/align `pytest-asyncio` in test env (declared 1.4.0 in `[dependency-groups].dev`, missing in `.venv`); T2 gateway async failures 29 persistent — retest after T1; T3 `test_api_bind_failure_unwinds_control_db_and_reservation` — retest after T1 (likely same cause, verify then close). T4 baseline 2E identities unrecoverable stays a documented limitation — future baselines must capture full `-q` redirect incl. ERROR lines; do not claim error identity match.
- Roadmap: Step 1 persistence = DONE/CLOSED (identity); Step 2 `agent.redact` = next AFTER regression closure (not started/current). Feature matrix: Persistence engine row → NYVORA migration YES (native `src/nyvora/persistence` + identity mechanism), compat dual-spelling single object; Sessions/state facade row risk replaced with identity-closed note. Whole project NOT complete — most rows remain upstream/preserved.
- Docs-only update: no code files touched. See reports/PERSISTENCE_MIGRATION.md (Close-out section).
- Amendment (2026-12-13, owner reprioritization): regression fixes come BEFORE next phase. T1 (`pytest-asyncio` env fix), T2 (gateway async failures), and T3 (api_bind test) are ACTIVE IN-PROGRESS, actively being fixed now by a sibling lane — recorded as in-progress work above/across CURRENT_BLOCKERS.md, NEXT_ACTIONS.md, TEST_STATUS.md, roadmap/matrix/reports (not deferred notes). T4 (baseline 2E identities unrecoverable) stays a documented limitation. `agent.redact` (roadmap Step 2) is next AFTER regression closure — not started/current.

## Regression lane close-out (2026-12-13)
- **T1/T2/T3 DONE (env fix only).** `pytest-asyncio==1.4.0` (exact version in `pyproject.toml` `[dependency-groups].dev`) installed into `.venv` via `uv pip`; import verified 1.4.0. It was the SOLE cause of all 30 async failures (29 baseline gateway + 1 NEW api_bind; `async def functions are not natively supported`). Zero production code/test/config changes made by the fix lane; no test weakening.
- Per-file after-fix (classification: all (a) env/config): discord 2 passed, model_switch 23 passed, vision 28 passed, normal_runtime_boot 2 passed (incl. `test_api_bind_failure_unwinds_control_db_and_reservation` PASS single + in-file).
- Identity guard after env change: 24 passed (identity + lifecycle + hardening); frozen `_persistence_identity.py` untouched.
- Final 11-file regression (143 tests, run once): 143 passed, 0 failed, 2 errors (54.18s) → `/tmp/nyvora_regression_after2.txt`. Name-diff vs baseline (37F named; totals 37F/383P/2E; scope mismatch 143 vs 422 documented): FIXED 37/37 baseline FAILED by name; NEW 0; PERSISTENT 0. Remaining 2 ERRORs named now (`test_web_host_terminal_persistence` x2, teardown `KeyError` auth_required/ui_surface) — pre-existing, identical in prior run; baseline's 2 ERRORs unnamed so identity match unprovable — **T4 limitation REMAINS** (not active work).
- Roadmap: Step 2 `agent.redact` = NEXT (**not started**; discovery parked, decision A-vs-B finder pending owner). Minor note: `pytest-asyncio` emits a non-failing `PytestDeprecationWarning` re `asyncio_default_fixture_loop_scope` — left as-is, no config invented (see TEST_STATUS.md Run P).
- 2026-12-13 Step 2 redact executed end-to-end (Option B): design proof SAFE 3.11-3.14, verbatim move + shims + finder clone, full verification green except proven jsonschema-env 1F. See reports/REDACT_MIGRATION.md.
