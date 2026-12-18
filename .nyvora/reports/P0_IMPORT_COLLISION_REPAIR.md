# P0 Import Collision Repair (2026-12-12, owner-authorized P0 only)

## Root cause (proven by execution, not inference)
`src/nyvora/core/bootstrap.py` line 623 computed
`_root = Path(__file__).resolve().parent`. At the pre-move location
(`nyvora.bootstrap.py` at repo root) that meant the install root.
After the ADR-0003 move into `src/nyvora/core/`, `.parent` is the
core directory itself. At import time the module called
`harden_import_path(str(_root))`, planting `src/nyvora/core` at
`sys.path[0]`. The first bare `import platform` in the boot chain
(`nyvora.cli/config.py:17`) then bound NYVORA's
`src/nyvora/core/platform.py` (no `.system`) instead of stdlib
`platform` → `AttributeError` on every CLI path beyond `--version`.
Traced live with a sys.path insert-watch: insert originated at
core/bootstrap.py:648 import-time call. A/B: `--help` green at
bc5b0ef5 (pre-platform-unit), broken at HEAD — hence a wave-2
regression. Latent twin: `core/time.py` vs stdlib `time` (masked by
import order; `core/bootstrap.py` and `runtime_env.py` bare-import
stdlib `time`, so any future planting would break them silently).

## Chosen architectural fix (permanent, not a workaround)
Two layers, both required:
1. **Root-anchor correction**: `_root` in core/bootstrap.py now uses
   `parents[3]` (repo root from src/nyvora/core/), matching the
   already-correct anchor in `core/home.py` `_INSTALL_ROOT` and in
   core `harden_import_path`'s own default. The core directory is
   never planted on sys.path. (paths_misc `_module_anchor_parent`
   audited: compat-first with `.parent` fallback — intent preserved,
   no planting; unchanged.)
2. **Rename stdlib-colliding modules**: `core/platform.py` →
   `core/platform_detect.py`; `core/time.py` → `core/timeutil.py`.
   A core module must never carry a stdlib name: any future path
   insertion (by us, pm, or tooling) can then never shadow stdlib.
   Compat preserved two ways: (a) git renames keep history;
   (b) legacy dotted names `nyvora.core.platform` /
   `nyvora.core.time` remain importable — `nyvora.constants` shim
   registers both aliases to the renamed modules; `nyvora.timeutil`
   shim registers `nyvora.core.timeutil` alongside its pre-existing
   `nyvora.core.time` registration. Function-level identity (the
   real compat contract: rebinds) verified by test.
   Audit of all 14 core filenames against `sys.stdlib_module_names`:
   exactly these two collided; the other 12 are safe. A regression
   test now enforces this permanently.

## Files changed
- Renamed: `src/nyvora/core/platform.py` → `platform_detect.py`;
  `src/nyvora/core/time.py` → `timeutil.py` (git mv, content intact).
- `src/nyvora/core/bootstrap.py`: `_root` anchor fix + comment.
- `src/nyvora/core/runtime_env.py`, `security.py`: import renamed module.
- `nyvora.constants.py`: import `platform_detect`; register legacy
  aliases `nyvora.core.platform` + `nyvora.core.platform_detect`.
- `nyvora.timeutil.py`: import `timeutil`; register `nyvora.core.timeutil`
  alias; header comment updated.
- Tests: `tests/nyvora/test_home_parity.py`, `test_time_parity.py`
  imports renamed; alias-identity test added;
  `tests/nyvora/test_no_stdlib_shadowing.py` created (3 guards:
  filename census, live stdlib-survival through the shim chain,
  no bare core-sibling imports in core files).

## Before / after test results (executed)
BEFORE (HEAD 1929d5e6): `nyvora --help` CRASH (AttributeError
platform.system), `nyvora --help` CRASH; `--version` both OK.
AFTER (this change, fresh HOMEs, cwd=/tmp and cwd=repo):
- `nyvora --help` exit 0, usage: nyvora …
- `nyvora --help` exit 0, usage: nyvora …
- `nyvora --version` → NYVORA v1.0.2+20.g1929d5e.dirty …
- `nyvora --version` → NYVORA AGENT v1.0.2+20.g1929d5e.dirty …
- stdlib `platform.system()` → Linux; `time.monotonic()` works;
  `platform.__file__` is the stdlib path (verified after the full
  shim chain in a fresh interpreter by the new guard test).
- Affected suites pre-fix baseline: 114 passed / 3 skipped.
- Post-fix sweep (tests/nyvora/ + constants + logging suites +
  profile scope + bootstrap closure + neutral + skin/banner):
  **285 passed, 7 skipped, 1 failed** — the sole failure is the
  pre-existing, documented `test_aiohttp_access_line_...`
  (pytest-asyncio absent in this env; unchanged before/after).
- Home isolation intact: fresh HOME launch creates `~/.nyvora`
  (nyvora) / `~/.nyvora` (nyvora) as before.

## Compatibility impact
- Public interfaces unchanged; legacy dotted module names still
  importable; function object identity across shims preserved
  (tested). No legacy code deleted; bridges intact. Isolated-stage
  fallbacks untouched (shims only rebind when src/ present).
- `pm` isolated stages unaffected (they ship nyvora.constants /
  nyvora.bootstrap without src/).

## Remaining risks
- `sys.path.insert(0, src)` in shims is now harmless for stdlib
  names (no collisions remain in core/), but future core modules
  must pass the new census test before landing.
- Windows paths unexercised here (Linux env) — unchanged from prior
  units; windows-marked suites skip.
- This repair does NOT make NYVORA independent: boot still routes
  through nyvora.cli.main by design (ADR-0002). It restores reliable
  startup for both CLIs, which the roadmap Step 0 required.
