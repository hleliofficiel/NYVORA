# NYVORA Wave 3 — Independence Proof (Phase 6 evidence)

## Probe 1 — identity unification (both import orders)
Legacy-first and native-first imports in ONE process return the
identical module objects:
- `persistence.sqlite._holder is nyvora.persistence.sqlite._holder` → True
- `persistence.sqlite._schema_ddl` identity → True
- `persistence_assembly.open_persistence is nyvora.persistence_assembly.open_persistence` → True
- native-first `..._state.dbfile` unified under legacy name → True

## Probe 2 — native-only execution (legacy tree physically hidden)
With `persistence/`, `persistence_assembly.py`, `sqlite_support.py`,
`storage_*.py` moved OUT of the tree:
- `import nyvora.persistence_assembly` resolves to
  `src/nyvora/persistence_assembly.py`
- `nyvora.core.state.SessionDB` create/append/read/close works:
  readback = "true native independence"
- Module audit: ZERO persistence modules loaded from outside
  `src/nyvora/` → **TRUE NATIVE INDEPENDENCE: PASS**
(Legacy tree restored byte-identical after the probe.)

## Probe 3 — facade integration in normal tree
`SessionDB(db_path=tmp/state.db)`: create_session + append_message
+ get_messages readback OK; store file created. Deprecation warning
(emitted by the pre-existing facade) unchanged.

## What independence does NOT yet mean
- Boot still enters via `nyvora.cli.main` (ADR-0002); engine-level
  independence is proven, product-boot independence is roadmap
  Step 4 territory.
- Documented lazy bridges remain (session_rules, sqlite_safe_read,
  runtime_ownership, utils helpers) — interfaces, not storage.
- Legacy shims are still required for the LEGACY dotted names by
  design (compat); they contain no storage logic.

## Regression comparison (Phase 7) — ACTUALS
- Engine: baseline 3004 passed / 18 skipped / 10 failed / 1 error
  (442s) → post-move **3004 / 18 / 10 / 1 (414s)**, identical named
  failures (async-plugin absences + order-sensitive wal-guard pair
  that passes isolated + repair test). Zero new failures.
- Facade slice: baseline 4980 / 57 / 1 (337s, smaller selection) →
  final clean run **5047 / 61 / 2 (303s)**: sole failures are the
  baseline removal-guard + the documented aiohttp async env
  failure. Identity + logging parity pass inside the suite.
- Logging parity mega-run caveat (pre-existing, proven): fails
  deterministically after `test_nyvora.state_standin.py` in one
  process because AIAgent construction registers the fake hermetic
  home in the process-global logging queue and nothing resets it
  (canonical runner is per-file-process). Not a Wave-3 regression;
  fix candidate = `_reset_queued_handlers()` in the test fixture
  (deferred — outside Wave-3 scope).
