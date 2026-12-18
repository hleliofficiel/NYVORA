# NYVORA Wave 3 — Persistence Discovery (Phase 1, pre-implementation)

Branch `nyvora/phase-0-foundation`, discovery on HEAD `de7ca1f2`
(P0 repair preserved). No implementation code changed in this
phase. All counts measured on tracked files.

## 1. Inventory — what "the persistence engine" actually is

| Layer | Files | Lines | Role |
|---|---:|---:|---|
| `persistence/core/` | 16 | 1,439 | Backend-neutral contracts: 34+ Protocol classes, error taxonomy (398-line errors.py), ProfileScope, health, io_guard ratchet |
| `persistence/conversation/` | 6 | 3,343 |typed conversation repository contracts |
| `persistence/authority/` | 7 | 2,546 | typed authority repository contracts |
| `persistence/gateway/` | 2 | 1,302 | typed routing/hosted-room contracts |
| `persistence/workers/` | 8 | 961 | typed worker/execution contracts |
| `persistence/housekeeping/` | 4 | 565 | typed housekeeping contracts |
| `persistence/sqlite/` | ~128 | 47,421 | THE ENGINE: SQLite backend implementing every contract |
| `persistence_assembly.py` | 1 | 428 | The one door: provider selection, handle lifecycle, profile routing |
| `sqlite_support.py` | 1 | 1,073 | Shared SQLite helpers (journal-mode policy, PRAGMAs, tracked connections) — 92 importer refs tree-wide, 9 inside persistence |
| `storage_errors.py` / `storage_limits.py` / `storage_user_copy.py` | 3 | 406 | Error classification (20 consumers), limits (11), user-copy text (35) |
| **Total** | **186** | **59,484** | |

Sub-packages of the SQLite backend: `conversation/_store` (43 files,
session/message/search/compression stores), `authority` (20),
`gateway` (16), `_state` (14: dbfile/repair/holders/guard/lockguard/
writers), `admin` (11: backup/doctor/recovery/lost&found),
`workers` (9), `housekeeping` (7).

## 2. Architecture as discovered (dependency graph)

```
consumers (320 files import persistence*; 139 refs to assembly)
   │  contracts only: persistence.core/conversation/authority/...
   ▼
persistence_assembly ──provider(config.yaml persistence.provider)──▶ sqlite ONLY known provider
   │  open_persistence / open_persistence_reader / storage_health
   ▼
persistence.sqlite.SQLiteBackend → SQLiteStore (process-shared per home)
   │  repositories registered per contract (register_repository)
   ▼
sqlite3 (WAL, SCHEMA_VERSION=35, state.db per profile home)
```

Boundary facts (measured):
- Only `persistence_assembly` names a backend package (its own
  docstring rule). Only 5 files outside `persistence/` import
  `persistence.sqlite` directly: `nyvora.cli/update_downgrade_guard`,
  `gateway/run_bootstrap`, `tools/session_search_tool`,
  `src/nyvora/core/state.py` (+1).
- Engine outward imports are almost entirely stdlib (json/time/
  sqlite3/logging/threading/hashlib). True cross-boundary set:
  `session_rules.*` (72 import lines — turn/activity/automation
  vocabulary), `nyvora.constants` (10, mostly lazy: home/profile
  resolution — already NYVORA-native via core.home when src/),
  `nyvora.cli.sqlite_safe_read` (tracked-connection helpers, ~10
  lazy sites), `gateway.runtime_ownership` (2, admin reconcile),
  `utils` (`atomic_json_write`, `safe_json_loads`, 2 lazy),
  `nyvora.startup_watchdog` (2), `storage_errors` (10).
- NYVORA bridges INTO the engine today: `src/nyvora/core/state.py`
  facade (687 lines) delegates storage to `persistence_assembly`
  (`open_persistence`, `open_persistence_reader`, `store_location`,
  `storage_health`) and imports contract types/errors from
  `persistence` / `persistence.conversation.*` lazily. This facade
  is the integration seam for Wave 3 — it must NOT be rewritten.

## 3. Storage format & safety mechanisms (as-is, to preserve byte-level)
- Format: SQLite, WAL journal mode with DELETE fallbacks and a
  never-live-downgrade rule (`sqlite_support`), per-profile
  `state.db` under the home dir, `SCHEMA_VERSION = 35`.
- Atomicity: domain operations on owning repositories (no public
  unit-of-work, by design); writer mutex with patience/timeout;
  holder registry tracks live connections (`_state/holders`,
  `lockguard`, `lockowners`).
- Corruption: header quarantine (damaged bytes moved aside
  byte-identical as `state.db.notadb-<ts>.bak`, never deleted —
  proven in Wave-2 state tests), repair module (1,238 lines),
  lost-and-found recovery, doctor/backup admin (tracked-open
  semantics: admin opens are tracked by the holder registry).
- Replacement detection: store identity checks raise
  `StoreReplaced`/`StoreQuarantined`; read-only handles refuse to
  adopt replaced files.
- Concurrency: process-shared backend per home key, refcounted
  handles, read pool + long reads, async (`aio`) views over the
  sync engine, executor for store ops.
- Isolation: ProfileScope is the only routing input; a handle acts
  on its profile only; no verb takes a scope.
- io_guard: ratchet forbidding storage I/O inside in-memory locks
  unless allowlisted (55-line allowlist, burn-down debt in
  gateway SessionStore — outside engine, untouched by Wave 3).

## 4. Consumers & test surface
- 320 non-test files import `persistence*`; engine-adjacent test
  tree: `tests/persistence_sqlite/` (406 files) + conformance
  cells (`tests/conformance/persistence/`) + contract tests +
  facade suites (`tests/test_nyvora.state_*`, `tests/nyvora/
  test_state_parity.py`).
- Tests patch ENGINE-INTERNAL module objects at scale
  (210 refs `persistence.sqlite.conversation._store.sessions`,
  158 `...messages`, 148 `..._holder`, 48 `..._state`, etc.) and
  `persistence_assembly.*` (54 refs). **This is the binding
  constraint**: whatever object the engine code runs as, patches
  must reach it.

## 5. Migration design (Phase 3 decision, evidence-based)
Move the engine VERBATIM into `src/nyvora/persistence/` keeping the
package name `persistence` and the full submodule layout, shipped
via the existing pattern:
- Physical home: `src/nyvora/persistence/**` (contracts + sqlite
  backend + assembly), plus `sqlite_support`/`storage_*` as
  `src/nyvora/sqlite_support.py` etc. (top-level names preserved —
  66 non-engine consumers import them by those exact names).
- Legacy `persistence.py` package (repo root) becomes the compat
  shim: when `src/` present it registers each native module object
  under its legacy dotted name (`sys.modules["persistence.sqlite…"]
  =" nyvora sibling) so EVERY existing import, patch target, and
  object identity resolves to the one native implementation.
  Direction: legacy → native. Native code imports siblings by
  relative/dotted `persistence.*` names which resolve (via the
  registration) to itself — no `nyvora→nyvora` delegation anywhere.
- `persistence_assembly` shim follows the same pattern.
- Cross-boundary lazy imports inside the moved engine keep working
  unchanged (session_rules, nyvora.cli.sqlite_safe_read, utils,
  gateway.runtime_ownership are NOT persistence; they stay as
  documented bridges — migrating them is out of Wave-3 scope).
  `nyvora.constants` imports resolve to the already-native
  core.home through the existing shim when src/ is present.
- Internal relative imports (`from .core…`, `from .._state…`)
  survive the move unchanged because the package path is identical.

### Stop-condition check (Phase 1 gate)
- No destructive data migration: format, schema version, WAL
  policy, quarantine behavior all preserved verbatim. ✔
- No undocumented storage format: SQLite state.db, schema v35,
  documented in `_schema_ddl.py`. ✔
- No critical dependency that cannot be preserved: identified
  bridges (session_rules vocabulary, tracked-connection helpers,
  runtime_ownership) are lazy and interface-stable; they are
  documented, not migrated. ✔
- Risk noted honestly: 59k-line verbatim move is mechanical but
  large; patch-identity constraint (§4) dictates the alias
  registration approach — any deviation (e.g. rewriting imports to
  `nyvora.persistence.*` inside the engine) would break hundreds of
  patch sites and is rejected.

## 6. What is NOT persistence (explicitly out of scope)
- `src/nyvora/core/state.py` facade (already NYVORA-native) — seam
  only, no rewrite.
- `session_rules`, `agent.redact`, `utils`, `nyvora.cli`
  (sqlite_safe_read), `gateway.runtime_ownership`, PM — bridges.
- All on-disk data in any real home — untouched; tests use tmp.
