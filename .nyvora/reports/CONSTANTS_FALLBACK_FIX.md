# Constants shim fallback fix (post-3ed27113 regression, fixed same day)

## Defect found by importer audit (owner-required check)

The Phase-0 constants migration made `nyvora.constants` import
`nyvora.core.home` **unconditionally**. Two upstream test lanes caught
what the earlier slices did not:

1. `tests/pm/test_bootstrap_import_closure.py` (3 failures): stages
   copy `nyvora.constants.py` alone into a temp dir (no `src/nyvora/`);
   the unconditional import broke the minimal bootstrap closure —
   exactly the "ships beside" contract the module header promises.
2. `tests/neutral/test_neutral_module_imports.py` (2 failures): the
   neutral-import guard refused `nyvora` (not in its allowlist).

Both were green on the pre-migration tree (verified by stash A/B).

## Fix (this change)

`nyvora.constants.py` restored to the full original bodies (1,826 lines,
from `8566fd56`) plus a conditional tail:

- `src/nyvora` present → core implementations rebind every legacy name
  (same behavior as `3ed27113`, shared state objects, module-subclass
  scalar bridge, reload latch reset — all unchanged).
- `src/nyvora` absent → the original local bodies remain in effect.
  Isolated-stage behavior is therefore byte-identical to upstream.
- Neutral test: `nyvora` added to `ALLOWED_AT_LOAD` with a comment
  citing ADR-0003 (the guard's purpose — no *application* packages —
  is preserved; `nyvora.core.home` is stdlib-only foundation code).

Also fixed in passing: `tests/nyvora/test_state_sync.py` no longer
reloads `nyvora.core.home` in-process (it leaked a half-reinitialized
core into later tests in the same process — caught by running the
guard suite after it).

## Verification (executed)

- Combined run (closure + neutral + skin + constants + display + warn
  + parity + sync + core + identity + retired-guard):
  **236 passed, 3 skipped.**
- Isolated stage without `src/`: import + mkdir succeed via local bodies.
- Live: `nyvora --version` → NYVORA…; `nyvora --version` → NYVORA
  Agent… (unchanged); fresh-HOME isolation intact.

## Lesson recorded for later units

Any future conditional import in a boot-path module must be guarded
(`src/` presence check or try/except with local fallback) and tested
in BOTH modes (full checkout + isolated stage + neutral guard) before
commit. The per-unit gate now includes the closure/neutral lanes.
