# Dir ACL Migration Report (ADR-0003 wave 2, unit 3 — 2026-12-12)

## Moved
- `nyvora.dir_acl.py` (485 lines) → `src/nyvora/core/dir_acl.py` (real
  implementation; docstring adapted). `nyvora.dir_acl` keeps original
  bodies + conditional tail: core rebind when `src/nyvora/` present,
  local bodies in isolated stages (verified).

## Compat seams added in the core (measured by test failures, then fixed)
1. `_via_compat` routing for `process_is_elevated`, `grant_user_access`,
   `_grant_with_pywin32` (legacy patches steer `make_user_dir`).
2. `_call_whoami_sid` + `_run_subprocess` (legacy patches on
   `_whoami_sid` and `subprocess.run` steer the icacls path).
3. `_call_iter_tree` (legacy patch on the tree walk steers grants).
4. `_granted` rebinding sync via module subclass in the compat module
   (legacy `nyvora.dir_acl._granted = set()` replaces the core slot).
One authoring bug in the migrated copy (lru_cache decorator landing on
the seam helper instead of `_whoami_sid`) was caught by the suite and
fixed before commit.

## Tests (executed)
- BEFORE: dir_acl suites green (28 passed, 6 skipped); parity red by
  construction (3 failed).
- AFTER: parity + legacy dir_acl (+windows) + closure + home/scope/
  state/core + identity + constants + display + warn + retired-guard
  + neutral → **256 passed, 9 skipped** (single combined run).
- Isolated stage (dir_acl alone): make_user_dir works via local bodies.
- Permission behavior on POSIX verified (create/repair/memo semantics);
  Windows elevated paths covered by the windows-marked suite (skipped
  here, unchanged).

## Remaining
- Importers via shim (52 files). `nyvora.constants.mkdir_under_*` already
  resolves ACL through the compat seam by module name — now lands on
  core code when src/ is present, same behavior.
