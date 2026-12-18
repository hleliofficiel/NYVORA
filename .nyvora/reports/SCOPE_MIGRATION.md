# Scope Migration Report (ADR-0003 wave 2, unit 2 — 2026-12-12)

## Moved
- `nyvora.scope.py` (330 lines) → `src/nyvora/core/scope.py` (345 lines,
  real implementation; only the module docstring adapted).
- `nyvora.scope.py` keeps the original bodies + a conditional tail:
  when `src/nyvora/` is present, every public/private name rebinds to
  the core (same classes, same ContextVar object, same _EMPTY);
  when absent (isolated stages), local bodies serve. The compat module
  also registers itself as `nyvora.core.scope` so `sys.modules` peeks
  (`home.get_home_override` reads `sys.modules["nyvora.scope"]`) and
  direct core imports see one state.

## Why this unit is safe
- stdlib-only (weakref/contextvars/dataclasses); no foundation imports.
- The ContextVar name string ("nyvora.scope_state") is unchanged, so
  context identity is stable across the move.
- Direct `_STATE` readers in tests (2 sites in test_runtime_scope.py)
  read the same object through both names.

## Tests (executed)
- BEFORE flip: tests/nyvora/test_scope_parity.py 4 failed (expected:
  modules not yet unified), tests/agent/test_runtime_scope.py green.
- AFTER flip: scope parity (5) + runtime_scope + home parity +
  state sync + nyvora.constants → **173 passed, 3 skipped** (combined
  run with the previous combined order).
- Isolated stage (no src/): push/pop via local bodies OK.
- One test-authoring fix: BoundSecrets requires profile_home; the
  parity test now constructs it correctly (not a product change).

## Remaining
- Importers still use legacy names via shim (34 files).
- `agent.runtime_scope` (binding layer above scope) stays foundation
  code — future unit candidate, not in this wave.
