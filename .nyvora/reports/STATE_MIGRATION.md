# State Migration Report (ADR-0003 wave 2, unit 8 — 2026-12-12)

Scope per owner approval: `nyvora.state` only. No logging, no utils,
no deletions, no push.

## Key finding (analysis, recorded pre-implementation)
`nyvora.state.py` is itself a deprecated compatibility stand-in
(removal scheduled upstream at v0.27.0): it holds no SQL. The real
engine is `persistence` + `persistence_assembly` over SQLite.
This migration moves the stand-in's own logic for real into NYVORA;
the engine stays behind documented lazy bridges (its own future wave).

## Changed files
- Created: `src/nyvora/core/state.py` (669 lines) — SessionDB facade
  (lifecycle, reopen identity checks, collected-handle reaper),
  AsyncSessionDB, deprecation surface, storage_state helpers.
  Faithful move; only the header adapted.
- Modified: `nyvora.state.py` — original bodies + conditional rebind
  tail (same classes/objects; module `__getattr__` deprecation surface
  remains authoritative in the shim). Isolated stages unchanged.
- Created: `tests/nyvora/test_state_parity.py` (7 tests).
- Docs: PROGRESS.md analysis + this report + TEST_STATUS Run M.

## Dependency graph
- Engine bridges (lazy, documented): persistence_assembly
  (open_persistence/open_persistence_reader/profile_scope/
  store_location/storage_health), persistence conversations/search/
  maintenance/state_meta, sqlite_support, storage_errors/limits,
  session_retention, gateway media root, nyvora.cli.session_export.
- Forwarded names (~30) resolve to those owners exactly as before.

## Safety (verified by execution)
- Replaced state.db after close: StoreReplaced (never silently adopted).
- Quarantined store: StoreQuarantined on reopen path.
- Read-only handle after close: RuntimeError.
- Corrupt file: engine quarantines the damaged bytes ASIDE
  (`state.db.notadb-<ts>.bak`, byte-identical, never deleted) and
  starts fresh with a loud log + recovery instructions — asserted.
- Profile isolation: two homes, disjoint transcripts (tested).
- Unclosed-handle reaper: deadlock-free collection verified by the
  upstream collected suite (child-process faulthandler cases green).
- No code path in this module discards or overwrites user state.

## Tests (executed)
- BEFORE: standin suite 38 passed + 1 pre-existing failure
  (`test_the_stand_in_is_removed_before_its_removal_release_ships` —
  upstream guard demanding stand-in removal at v0.27.0; the running
  version already satisfies it. Pre-existing, unrelated to behavior;
  removal itself belongs to the persistence wave, not this unit).
- AFTER combined (state parity + standin + collected + registry +
  runtime_scope + home/scope parity + constants + closure + neutral):
  **254 passed, 3 skipped, 1 known pre-existing failure** (above).
- Standalone: NYVORA state facade operates with `nyvora.state` never
  loaded (isolated dir).
- Regressions found & fixed during migration: reaper class patch
  steering (compat seam + typed rebuild + stale stand-in guard);
  corrupt-file contract expectation corrected to the engine's actual
  quarantine-aside behavior (asserted byte preservation).

## Remaining NYVORA bridges
1. Storage engine (`persistence*`, `sqlite_support`, `storage_*`) —
   future persistence wave.
2. Legacy import surface via shim (28 importers) until rewired.
3. The removal-guard test failure (pre-existing, above) — resolves
   when the stand-in's removal set lands in the persistence wave.

## Unresolved risks
- Engine-level corruption/quarantine logic unchanged (not in scope);
  this unit proves the facade preserves it, not the engine itself.
- Canonical full suite still direct-pytest slices (pm timeout).
