# utils — dependency & migration-risk analysis (ADR-0003 phase 1)

Measured 2026-12-12 on tree @8566fd56. No migration performed; this note
is the risk record the owner asked for before any unit moves.

## Actual modules (utils/ has 9 modules, 2,342 lines — not 10)

| Module | Lines | Direct importers (`from utils.X import`) |
|---|---|---|
| files.py | 941 | 30 |
| url_safety.py | 745 | 31 |
| text.py | 111 | 23 |
| spill_safety.py | 92 | 9 |
| atomic_rename.py | 89 | 2 |
| urls.py | 70 | 1 |
| env.py | 121 | 5 |
| git.py | 39 | 5 |
| path_safety.py | 30 | 7 |
| __init__.py (re-exports) | 104 | 397 (`from utils import ...`) |

## Risks / blockers to a clean first move

1. **The `utils` namespace is the real surface, not the submodules.**
   397 files import from the package `__init__` re-exports. Moving
   submodules without moving the re-export layer breaks the majority
   of importers. Any move must relocate `__init__.py` semantics
   (or a compat shim) in the same step.
2. **utils is not a pure leaf.** Four modules import foundation code:
   - `atomic_rename.py` → `nyvora.platform.host.machine_name`
   - `files.py` → `nyvora.yaml_io`
   - `spill_safety.py` → `nyvora.dir_acl.make_user_dir`
   - `url_safety.py` → `nyvora.constants.get_nyvora_home_override`
   So "move utils first" silently assumes nyvora.platform, nyvora.yaml_io,
   nyvora.dir_acl, and part of nyvora.constants already have NYVORA
   homes — they don't yet. utils is a *second-wave* unit, not a first.
3. **Test patching targets definition modules** (`utils/__init__.py`
   docstring: "Tests patch a name in the module that defines it"), so
   parity tests must patch-check the moved module, not the re-export.

## Recommendation

First migrated unit stays `core/constants.py` (already scaffolded,
parity-tested, delegates to the foundation resolver — zero caller
risk). utils moves only after `nyvora.platform.host`, `nyvora.yaml_io`,
`nyvora.dir_acl`, and the constants home-resolution subset have
NYVORA equivalents, and its `__init__` re-export layer moves with it
behind the compat shim. No utils code was moved in this phase.
