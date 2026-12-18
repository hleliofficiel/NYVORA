# Structure & Dependency Report — ADR-0003 Phase 1 (analysis + scaffold)

Date: 2026-12-12 · Owner-approved scope: analysis + skeleton inside the
existing NYVORA/ tree only. **No unit moved, no file deleted, no push.**

## Decisions applied (owner, 2026-12-12)

1. Project stays at `NYVORA/` — no new project folder, no path change.
2. New/migrated code lives in `src/nyvora/`.
3. First experimental phase = analysis of `core/constants.py` + `utils`;
   no move before dependency/risk analysis (this report).
4. `.nyvora/` remains the private internal-docs home (not moved to docs/).
5. `docs/` is for public user/developer documentation (existing `apps/docs`
   + any future public docs; untouched in this phase).
6. Runtime data/secrets stay outside source under `NYVORA_HOME`.
7. Original NYVORA files are never deleted before their functions are
   migrated and tested (nothing was deleted in this phase).

## Scaffold created (empty packages + one real module)

src/nyvora/{__init__, cli/, core/, memory/, models/, tools/, gateway/,
agents/, sandbox/, integrations/} and compat/__init__.py — all empty
docstring packages. The single implemented module is
`src/nyvora/core/constants.py`: the NYVORA-native path API
(get_data_home/get_process_home/home_key/display_home/get_config_path/
get_env_path) delegating to the foundation resolver, so behavior is
identical by construction. No foundation code calls it yet.

## nyvora.constants dependency analysis (the critical path)

- Size: 1,826 lines, 109 top-level functions.
- Importer surface (top names): get_nyvora_home 1,214 · set/reset/get
  override 406/400/79 · nyvora_home_key 265 · get_default_nyvora_root 174 ·
  mkdir_under_nyvora_home 74 · get_process_nyvora_home 74 ·
  display_nyvora_home 71 · profile_name_for_home 52 · reasoning helpers
  (parse_reasoning_effort 35, resolve_reasoning_config 23,
  VALID_REASONING_EFFORTS 14) · get_nyvora_dir 26 · profile_cli_selector 21.
- Files importing nyvora.constants: 1,790. Files importing nyvora.cli: 5,214.
- Consequence: constants cannot move wholesale. The safe seam is the
  path/home subset (~15 names above), which is exactly what
  `nyvora.core.constants` now exposes. Profile/scope machinery
  (contextvars, pinning, tombstones) and reasoning-effort helpers move
  later, behind the compat shim, unit by unit.

## utils analysis

See UTILS_DEPENDENCY_RISK.md. Headline: 397 files use the `utils`
re-export layer; 4 of 9 modules import foundation code
(nyvora.platform.host, nyvora.yaml_io, nyvora.dir_acl, nyvora.constants).
utils is a second-wave move. No utils code was moved here.

## Verification (executed)

- `tests/nyvora/test_core_constants.py` + `tests/test_nyvora_identity.py`:
  **21 passed** (nyvora-mode parity, NYVORA-launch home under fake HOME,
  explicit-NYVORA_HOME mapping semantics, plus the 18 Phase-0 identity
  tests). Note: tests/conftest.py sandboxes NYVORA_HOME per-test, so the
  explicit-home-wins rule is asserted at the mapping level here and was
  already proven at process level in Phase 0.
- Scaffold import path: `src/` is not packaged yet; the parity test adds
  `src/` to sys.path (documented in-test). Packaging wiring
  (pyproject packages.find / editable src) is part of the first real
  migration step, not this phase.

## Risks & open items before any move

1. nyvora.constants profile/scope machinery is load-bearing in 1,790
   files — move only the path subset first (done, as API only).
2. utils re-export layer (397 importers) + 4 foundation imports.
3. Packaging: src/ layout needs pyproject wiring before `nyvora.*`
   imports work outside tests.
4. Canonical full-suite baseline still unestablished (pm prep timeout);
   parity evidence so far is direct-pytest slices only.
5. Entry point remains the Phase-0 conditional shim until the core
   migration completes (by design, ADR-0003 step 5).

## Requirement for the next step

Owner approval of this report + the constants-first order, then:
migrate the constants path subset for real (foundation delegates to
nyvora.core or vice versa behind compat), with the same parity tests.
No deletions until each unit's parity suite is green.
