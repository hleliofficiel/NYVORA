# Constants Path-Set Migration Report (ADR-0003, executed 2026-12-12)

Owner-approved scope: move the **real implementation** of the constants
path set into `src/nyvora/core/` as the primary source; compat shim for
legacy importers; parity before/after; audit all affected importers;
no behavior change for plain `nyvora`; delete nothing; no utils; local
only, no push.

## Files moved (implementation) / created / modified

Created:
- `src/nyvora/core/home.py` (895 lines) — the moved implementation:
  data-home resolution, platform/account defaults, root/layout/profile
  machinery, tombstones + retired-profile guard (audit hook stays
  registered here, once), mkdir guards, packaged/legacy dir resolution,
  node-dir listing, display/selector, secure_parent_dir, real-home
  candidates, config/env/skills paths. Standalone-verified: imports and
  resolves correctly with zero foundation siblings present.
- `tests/nyvora/test_home_parity.py` (11 tests) — before/after parity.
- `tests/nyvora/test_state_sync.py` (11 tests) — the owner's 8 checks.
- `.nyvora/decisions/ADR-0003.md`, this report.

Modified:
- `nyvora.constants.py` (1,826 → 1,246 lines): path-set bodies removed;
  a compat shim (now at the end of the file) re-exports every legacy
  name from `nyvora.core.home` — **same callables, same state objects**
  — plus the scalar-state bridge (below) and a reload latch-reset.
  Everything else (reasoning efforts, scratch, node probing, secure-dir
  policy, …) is untouched.
- `src/nyvora/core/constants.py` / `__init__.py`: facade now over
  `home.py` (was: delegation to `nyvora.constants`).

Deleted: nothing.

## Sync mechanism comparison (measured, then chosen)

Problem: three scalar slots (`_default_nyvora_root_memo`,
`_PINNED_PROCESS_NYVORA_HOME`, `_profile_fallback_warned`) are written
by legacy code/tests as `nyvora.constants.<name> = ...` (~35 sites,
incl. 16 subprocess reset scripts) and must stay one shared value
with the NYVORA core, in both directions, under monkeypatch
save/restore/delete and reload.

| Mechanism | Legacy→core | Core→legacy | monkeypatch undo | Verdict |
|---|---|---|---|---|
| Plain re-export (values copied at import) | ✗ stale | ✗ stale | n/a | Rejected (proven by smoke test) |
| Module-level `property` in globals | ✗ inverted (descriptor on module dict does not fire on attribute access) | ✗ | — | Rejected (measured in /tmp/bridge-lab) |
| PEP 562 module `__getattr__` | ✓ reads | ✓ reads | ✗ writes/deletes bypass it | Rejected (cannot intercept writes) |
| **ModuleType subclass (`__class__` swap) + delete-flag + seeded names** | ✓ immediate | ✓ immediate | ✓ delete honored, core keeps value, re-write rebinds | **Chosen** |

Chosen mechanism details: `_CompatModule` forwards the three names to
`nyvora.core.home` slots in `__getattribute__`/`__setattr__`; `__delattr__`
marks the name deleted (hasattr → False, core value preserved) which is
exactly what monkeypatch teardown needs; names are seeded into the
module dict at install so `setattr(..., raising=True)` finds them.
`importlib.reload(nyvora.constants)` re-executes the shim; the warning
latch is reset there to preserve the historical reload contract (the
memo/pin are deliberately not reset — see treating note below).

Compat seam for function patches: dozens of tests patch
`nyvora.constants.<fn>` (get_nyvora_home ×51, get_default_nyvora_root
×22, _get_platform_default_nyvora_home ×16, assert_named_profile_home_live,
named_profile_is_live, …). Internal callers in `home.py` that tests
steer (`mkdir_under_home`'s liveness check, `_warn_profile_fallback_once`'s
platform-default lookup, `display_home`'s default) resolve through the
compat module when loaded (`_via_compat`), falling back to the core.
This preserves pre-move patch semantics exactly; it is retired as
tests/importers rewire to `nyvora.core.*`.

## Verification (executed, Python 3.14.8, direct pytest)

BEFORE (HEAD `a858a571` tree): parity suite red by construction
(module absent); existing constants slice 100 passed / 3 skipped;
warn-latch + dotdot tests green in isolation.

AFTER (this change), single process:
`tests/nyvora/{test_home_parity,test_state_sync,test_core_constants}.py`,
`tests/test_nyvora_identity.py`, `tests/test_nyvora.constants.py`,
`tests/test_display_nyvora_home.py`, `tests/test_nyvora_home_profile_warning.py`,
`test_banner_distribution_label.py`, `test_top_level_value_flags_parity.py`,
`test_skin_engine.py`, `test_retired_profile_home_guard.py`,
`test_subprocess_home_isolation.py`, `test_secret_scope_pinned_launch_home.py`,
`test_serves_routed_profile_pin.py`, `test_routed_home_identity.py`,
`test_gateway_host_verbs.py`, `test_oauth_core_seams.py`
→ **271 passed, 3 skipped.**

Live: `nyvora --version` → NYVORA…; `nyvora --version` → NYVORA AGENT…
(unchanged); fresh-HOME isolation re-verified (`~/.nyvora` only /
`~/.nyvora` only).

Regressions found & fixed during migration (all re-verified green):
1. monkeypatch undo vs forwarded attribute → delete-honoring bridge.
2. `setattr(raising=True)` on missing seeded names → seed at install.
3. Internal calls bypassing legacy patches (assert-live, platform
   default, display default) → compat seam.
4. Reload not resetting the warning latch → reset in shim.
5. Test-expectation corrections (upstream behavior, asserted equal to
   the foundation result): profile_layout_name depth rule,
   profile_name_for_home default-root rule, empty-legacy-dir rule.
6. One pre-existing, unrelated failure unchanged before/after:
   `test_multiplex_requires_default_profile.py` (async plugin absent
   under direct pytest) — fails identically on HEAD; not a regression.

## Remaining dependencies / next steps (not done here)

- `nyvora.scope` (330 lines): `home.py` still peeks it via sys.modules
  and lazy-imports it in `set_home_override` — next core unit candidate.
- `nyvora.dir_acl` (mkdir/scrub): lazily imported by mkdir guards.
- Non-path bulk of `nyvora.constants.py` (~590 lines kept): reasoning
  efforts, scratch/tmp, node probing, secure-dir policy, subprocess-home.
- 1,790 importing files still use legacy names via the shim; rewire
  incrementally.utils remains second-wave (see UTILS_DEPENDENCY_RISK.md).
- Packaging: `src/` still reaches sys.path via shim/test insertion;
  pyproject packaging wiring belongs to the entry-point flip.
- Canonical full suite via `scripts/run_tests.sh` still unestablished
  (pm prep timeout); evidence here is direct-pytest slices, honestly
  scoped. `gateway/test_multiplex_requires_default_profile.py` needs
  the async plugin lane to run at all.
