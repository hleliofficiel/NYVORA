# NYVORA Wave 3 — Persistence Baseline (Phase 2, pre-migration contract)

Measured BEFORE any Wave-3 code change, on HEAD `de7ca1f2` (clean
tree). Synthetic/tmp data only; no production home touched.

## Exact baseline results
| Suite | Result | Time |
|---|---|---|
| `tests/persistence_sqlite/` (engine, full) | **3004 passed, 18 skipped, 10 failed, 1 error** | 442s |
| Facade slice: `test_state_parity` + `test_state_sync` + standin + standin_collected + `tests/contracts/` | **4980 passed, 57 skipped, 1 failed** | 337s |

Pre-existing failures (NOT migration regressions; must remain
identical after):
- Engine slice: 10 failed + 1 error, incl.
  `workers/test_runtime_worker_children.py::test_child_reserve_verifies_the_parent_claim_and_refuses_while_draining`
  (failed) and `core/test_state_db_repair_non_destructive.py::test_interrupted_snapshot_rolls_back_destination`
  (error). Full post-migration rerun will capture names to file.
- Facade slice sole failure:
  `test_nyvora.state_standin.py::test_the_stand_in_is_removed_before_its_removal_release_ships`
  — the v0.27.0 removal-guard (expects nyvora.state stand-in files
  deleted; pre-existing since the Wave-2 facade move, documented).

## Behavioral contract to preserve (verified by suites above)
- **Format**: SQLite WAL per profile home (`state.db`),
  `SCHEMA_VERSION=35`, journal-mode policy with DELETE fallbacks,
  never-live-downgrade. No format change in Wave 3.
- **CRUD/atomicity**: domain operations on owning repositories;
  no public unit-of-work. Writer mutex with patience/timeouts;
  process-shared backend per home key, refcounted handles;
  last-handle-close releases the store.
- **Corruption**: damaged header → bytes quarantined aside
  byte-identical (`state.db.notadb-<ts>.bak`), never deleted;
  fresh start with loud recovery logs. Repair/lost&found/doctor/
  backup admin operations with tracked-open semantics.
- **Replacement**: replaced file after open → `StoreReplaced`;
  quarantined store → `StoreQuarantined`; read-only handles refuse
  use after close (`RuntimeError`) and never adopt replacements.
- **Isolation**: ProfileScope routes everything; handle acts on
  its profile only; two homes → disjoint transcripts (proven).
- **Lifecycle**: lazy assembly on first use (open touches no
  file); profile_scope resolution; `open_persistence_reader`
  never creates/migrates/repairs; eager vs lazy open modes.
- **Concurrency**: read pool + long reads; aio views over sync
  engine; unclosed-handle reaper deadlock-free; scope ContextVar
  shared with migrated core.scope (same objects).
- **Errors**: contract error taxonomy by type; `storage_errors`
  classification by cause/SQLite code/text.
- **Identity**: tests patch engine-internal module objects
  (`persistence.sqlite.conversation._store.sessions` 210 refs,
  `...messages` 158, `..._holder` 148, `_state` 48…) and
  `persistence_assembly.*` (54 refs). Post-migration these patch
  targets MUST resolve to the identical module objects the engine
  executes. This identity contract is the design's hard constraint.

## Baseline done criteria
Counts above are the comparison target. Post-migration success =
same suites, same counts, same named pre-existing failures, zero
new failures. Anything else is a regression to fix or report.
