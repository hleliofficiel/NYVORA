# Constants Remainder Migration Report (ADR-0003 wave 2, unit 4 — 2026-12-12)

## Moved (real implementations, all under src/nyvora/core/)
- `platform.py` (194 lines): managed-Node discovery + host detection
  (termux/wsl/container) + WSL path translation.
- `runtime_env.py` (377 lines): subprocess-home resolution, scratch
  space (get/prune/due/usage/tmp-env/socket tmpdir), launch-only env
  keys, managed-system detection.
- `security.py` (163 lines): container/chmod-skip, uid/gid + chown,
  secure-dir policy, private-store creation. (Circular import with
  runtime_env resolved by a lazy managed-system import, as in the
  original single-module layout.)
- `reasoning.py` (155 lines): reasoning-effort parsing/resolution.
- `paths_misc.py` (230 lines): IPv4 preference, OpenRouter variants,
  venv resolution, first-party roots, update hints, scope normalization.

`nyvora.constants.py` keeps the original bodies + conditional rebinds
(core primary when src/ present; local bodies in isolated stages) —
same pattern as units 1–3. Nothing deleted.

## Compat seams added (each proven by a failing-then-passing test)
- platform: `get_nyvora_home` resolution for node dirs; `is_wsl` patch.
- runtime_env/security: `is_container`, `get_managed_system`,
  `_detect_container`, `_container_or_chmod_skipped` patches;
  `apply_scratch_tmp_env` internal routing.
- paths_misc: `nyvora_home_key` routing in `normalize_scope`;
  `__file__` anchor mirroring (tests simulate another checkout by
  patching `nyvora.constants.__file__`).
- Authoring fixes during move: missing `re` import, truncated
  parenthesized constants (extraction), missing derived constant
  `OPENROUTER_MODELS_URL`, security wrapper/body naming collision,
  missing home-helper imports. All caught by the suites below.

## Tests (executed)
- BEFORE (remainder suites): subprocess-home/ssh/fast-lane 62 passed.
- AFTER combined (constants + reasoning lanes + ipv4 + subprocess-home
  + parity/scope/dir_acl suites + closure + neutral):
  **208 passed, 3 skipped** in the final combined run; scratch +
  secure-dir slice separately **215 passed, 4 skipped**.
- Isolated stages re-verified at units 1–3 pattern (conditional
  fallback); full isolated re-check included in the final combined run
  via closure tests.
- Live: `nyvora --version` unchanged (verified at units 1–3; rechecked
  at commit time).

## Remaining in wave
- nyvora.bootstrap, nyvora.logging_setup, nyvora.state, nyvora.timeutil,
  nyvora.yaml_io (units 5–9 in PROGRESS.md) — owner-gated, not started.
- utils remains second-wave (owner order).
