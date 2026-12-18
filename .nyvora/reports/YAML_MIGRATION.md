# YAML Migration Report (ADR-0003 wave 2, unit 7 — 2026-12-12)

Scope per owner approval: `nyvora.yaml_io` only. No state/logging, no
utils, no deletions, no push.

## Changed files
- Created: `src/nyvora/core/yaml_io.py` — real NYVORA implementation
  (faithful move of the YAML 1.1 policy module; docstring adapted).
- Modified: `nyvora.yaml_io.py` — original bodies kept + conditional
  rebind tail (same classes/objects; isolated stages unchanged).
- Created: `tests/nyvora/test_yaml_parity.py` (10 tests: identity,
  1.1 booleans, nested/Unicode, empty/malformed, duplicate keys,
  aliases, unsafe tags ×4, round-trip preservation, streams, native).
- Docs: PROGRESS.md analysis + this report + TEST_STATUS Run L.

## Dependency graph (measured)
- Sole external dependency: ruamel.yaml 0.18.16 (+clib) — pinned.
- NYVORA imports in the module: none (before or after).
- Importers: 514 files (mostly `import nyvora.yaml_io as yaml`).
- Patch surface: `_RoundTripEmitter.expect_first_flow_mapping_key`
  (1 test), `YAML` factory (loader-graph test) — the latter now
  routed through a compat factory seam in the core `_load`.

## Security posture (unchanged, verified)
- All loaders `typ="safe"`: `!!python/object`, `!!python/object/new`,
  `!!python/name`, `!!python/module` payloads raise YAMLError and
  construct nothing (tested, native + legacy + isolated).
- Duplicate keys rejected; malformed docs raise YAMLError; tab
  indentation rejected.
- Aliases resolve as plain data. Known inherited risk (unchanged):
  alias-expansion memory amplification on hostile documents
  (ruamel behavior) — documented, not introduced.
- Per-call YAML instances (no shared state); loader graph released
  after load (memory contract preserved and tested).

## Tests (executed; same selection before/after)
- BEFORE: yaml suites (test_nyvora.yaml_io + indent + atomic roundtrip +
  comments ×2 + readonly) **402 passed**.
- AFTER (+ parity + env-bridge secrecy + constants + home parity +
  closure + neutral): **558 passed, 3 skipped**.
- Standalone: isolated dir, `nyvora.yaml_io` never loaded; load/dump/
  unsafe-rejection verified (ruamel from the project venv is a pinned
  third-party dependency, not NYVORA code).

## Remaining NYVORA bridges
1. Legacy name surface via shim (514 importers) until rewired.
2. YAML factory seam (`nyvora.yaml_io.YAML` patch steering `_load`).
No other coupling. ruamel.yaml remains the parser library by design
(the policy being migrated *is* the ruamel configuration).

## Known limitations / risks
- Alias-amplification on adversarial documents (inherited, above).
- Emitter/runtime behaviors are ruamel-version-sensitive (pinned).
- Canonical full suite still via direct-pytest slices (pm timeout).
