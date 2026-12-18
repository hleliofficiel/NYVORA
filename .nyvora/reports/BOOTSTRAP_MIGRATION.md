# Bootstrap Migration Report (ADR-0003 wave 2, unit 5 — 2026-12-12)

Analysis recorded pre-implementation in `.nyvora/PROGRESS.md`
("Bootstrap analysis") per owner instruction. Baseline (HEAD before
this unit): bootstrap+closure+neutral suites **89 passed, 9 skipped**.

## Moved (real implementation)
- `src/nyvora/core/bootstrap.py` (751 lines): the complete stdlib core
  executed for real — UTF-8/VT bootstrap, cwd-exe-search hardening,
  platform-ver suppression, never-free environ (glibc<2.41), import-path
  hardening, Happy-Eyeballs socket/urllib3 racers, cwd recovery, and
  the full import-time tail in the original order.
- `nyvora.bootstrap.py` keeps original bodies + conditional tail: when
  `src/nyvora/` is present every name rebinds to the core objects
  (same callables); isolated stages keep local bodies unchanged.

## Bridges (temporary, documented — foundation-coupled steps only)
1. `nyvora.agent_compat.compat.install` — guarded try/except at the original
   position (after settle); runs identically when present, no-ops in a
   standalone NYVORA tree.
2. PM activation gate (`pm.environments`, `_early_recovery`,
   `_parser.command_argv`, `venv_sync.prepare_launch/...`) — imported
   under an availability flag; when the foundation is absent the gate
   is skipped entirely (standalone mode), when present every branch
   (repair bypass, relaunch, degrade-with-remedy, exits) is unchanged.
3. `_settle_interrupted_update` early-recovery import + moved-aside
   fallback — lazy, as before.
4. `_pin_launcher_home` (nyvora.constants) and legacy post-swap handoff
   (update_handoff) — lazy, as before.
5. `export_scratch_tmp_env` — NYVORA-native first
   (`nyvora.core.runtime_env`), foundation twin as fallback.
None of these delegate the stdlib core. Seams (legacy patch steering):
`_stdlib_which`, `_whoami_sid`/`subprocess.run` (via dir_acl pattern),
`is_wsl` (platform), `harden_import_path` default-root `__file__` mirror.

## Independence evidence (executed)
- Isolated dir with only `src/nyvora/core/{bootstrap,home,scope,
  constants}.py`: `import nyvora.core.bootstrap` succeeds with
  `nyvora.bootstrap` never loaded; racer installs; **OK**. (Two
  module-level foundation imports were found by this proof and put
  behind bridges — see above.)
- Full checkout: legacy and core names are the same objects
  (`test_same_callables`); installers idempotent; init order preserved.
- Live: `nyvora --version` → NYVORA…; `nyvora --version` → NYVORA
  Agent… (unchanged).

## Tests (executed)
- BEFORE: 89 passed / 9 skipped (bootstrap+closure+neutral).
- AFTER combined (bootstrap parity + legacy bootstrap + closure +
  neutral + scratch + home/scope parity + constants + runtime_scope +
  runtime_selection): **313 passed, 13 skipped**.
- NYVORA-native import test (fresh interpreter, no legacy import) and
  real local socket connect through the racer: green.

## Remaining NYVORA dependencies after this unit
- Bridges 1–5 above (retire as nyvora.cli/pm/nyvora.agent_compat migrate).
- `nyvora.cli._parser.command_argv` used by the gate; `_early_recovery`,
  `venv_sync`, `update_handoff`, `update_lock` — foundation packages.
- Units 6–9 (logging/state/time/yaml) analyzed next; utils still gated.

## Proposed order for the remaining wave (dependency-based)
nyvora.timeutil (170 lines, leaf) → nyvora.yaml_io (197, leaf-ish) →
nyvora.state (655) → nyvora.logging_setup (1,077). Rationale in PROGRESS.md
update accompanying the next approval request.
