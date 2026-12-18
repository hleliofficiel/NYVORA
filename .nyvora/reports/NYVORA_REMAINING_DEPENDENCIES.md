# NYVORA Remaining Dependencies (2026-12-12, HEAD 91564536)

Ordered by blast radius. "Importers" = tracked .py files importing
the area. Bridge = documented temporary coupling from NYVORA core.

## Tier 0 — blocks operability NOW
1. **P0 stdlib shadowing** (`core/platform.py`, latent `core/time.py`
   vs stdlib names). Mechanism: shims put `src/` first on sys.path;
   first `import platform` in the boot chain binds NYVORA's module.
   Fix direction (approval-gated): rename modules off stdlib names
   and/or append `src/` instead of inserting first; add boot-path
   regression test. A/B: green at bc5b0ef5, broken at HEAD.

## Tier 1 — the boot chain (product cannot start independently)
2. `nyvora.cli` (5,957 importers; 999 files) — main(), config
   loading, update system, plugin runtime. NYVORA core bridges:
   config_effective/backend (time, logging), is_managed (logging),
   session_export (state), chat help (paths_misc). This is the
   final boss: everything routes here.
3. `nyvora.agent_compat.compat` (209 importers) — installed by bootstrap
   core via lazy bridge; PM activation gate (`pm/`, 609 importers)
   reachable only through nyvora.cli in product boots.

## Tier 2 — capabilities with native facades over upstream engines
4. `persistence` + `persistence_assembly` (2,859 importers) —
   storage engine behind `core/state.py`. SQLite WAL/repair/
   quarantine unchanged. Facade native; engine not.
5. `agent.redact` family (256 importers; ~20 modules in agent/) —
   redaction engine behind `core/logging_setup.py`. Formatter +
   per-profile policy + vault values. Setup native; depth upstream.
6. `agent` core loop (3,415 importers) — conversation, compression,
   providers' client layer. Only redactor + 1 kw-check bridged.

## Tier 3 — feature areas (preserved, untouched)
7. `gateway` (3,425), `tools` (1,343), `plugins` + model-providers
   (823 / ~30 providers), `tui_gateway` (1,096), `cron` (376),
   `approval` (321), `session_rules` (301), `speech` (126), `bots`
   (127), `browser` (73), `terminal_backends` (766; one peek),
   `acp_adapter` (159), apps/desktop/web/docs (thousands of files).
   All load through nyvora.cli/agent — indirect deps on Tiers 1–2.

## Tier 4 — utilities & cross-cutting
8. `utils` (479 importers; 10 files; 397 via `from utils import`
   re-export layer; 4 modules import foundation). Owner-gated.
9. `sqlite_support`, `storage_*` helpers — reached via persistence
   engine (rides Tier 2).
10. Distribution: package name `nyvora-agent`, `nyvora`/`nyvora-agent`/
    `nyvora-acp` scripts, installers, updater metadata — deliberate
    compat (ADR-0002); rename needs owner decision + release channel.

## What is genuinely native today
`src/nyvora/core/`: home, scope, dir_acl, platform, runtime_env,
security, reasoning, paths_misc, bootstrap (stdlib core), time,
yaml_io, state facade, logging_setup — 5,988 lines, each with
parity/security tests and a conditional shim. Native ≠ independent
in product boots until Tier 1 falls and P0 is fixed.
