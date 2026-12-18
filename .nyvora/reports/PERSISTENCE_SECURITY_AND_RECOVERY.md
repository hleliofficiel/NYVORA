# NYVORA Wave 3 — Persistence Security & Recovery (Phase 4 evidence)

The engine moved VERBATIM: every safety mechanism below is the
pre-existing implementation, unchanged byte-for-byte, now hosted in
`src/nyvora/persistence/`. No storage format change (SQLite WAL,
state.db per profile, SCHEMA_VERSION=35).

| Guarantee | Mechanism (unchanged) | Wave-3 evidence |
|---|---|---|
| No silent overwrite | Replaced-file detection → `StoreReplaced`; quarantined → `StoreQuarantined` | Facade parity green in final clean run (5047 passed; 2 failures both pre-existing/unrelated) |
| Corruption isolation | Damaged header quarantined byte-identical (`state.db.notadb-<ts>.bak`), never deleted; fresh start + loud logs | `test_state_db_repair_non_destructive` same pre-existing result as baseline (failed+error both sides) |
| Atomic writes | Domain transactions on owning repositories; writer mutex + patience; WAL durable barriers in sqlite_support | Engine suite identical to baseline (3004/10/18/1) |
| Interrupted writes | Repair/lost&found/doctor/backup admin with tracked-open semantics | Admin suites in engine slice — identical results |
| Permissions | Owner-only home/log policies via migrated core helpers (Wave 2); dir ACL native | Unchanged paths; suites identical |
| Profile isolation | ProfileScope-only routing; handle acts on its profile only | State parity isolation tests green in final run |
| Concurrency | Process-shared backend per home key, refcounted handles, holder registry, read pool, long reads | Engine + facade slices identical to baseline |
| Malformed input | Safe loaders + contract errors; duplicate-key rejection (yaml path, Wave 2) | Unchanged |
| Lock discipline | io_guard ratchet (allowlist travels with the move) | File moved verbatim; guard tests in slice |

Honest limits:
- The 10 pre-existing engine failures + 1 error are UNCHANGED
  (identical names post-move) — pre-existing defects in the
  foundation, not Wave-3 regressions; not hidden, not fixed here
  (out of scope).
- Windows-specific paths (darwinfds analogue, ACL grants) untested
  on this Linux host — same limitation as prior waves.
- No backup/restore drill was run against real user data (by rule);
  recovery behavior is covered by the engine's own admin suites on
  synthetic stores.
