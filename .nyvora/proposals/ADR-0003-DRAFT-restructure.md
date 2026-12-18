# ADR-0003 (DRAFT — for owner review, do not implement yet)

Status: PROPOSED by agent 2026-12-12. Supersedes the approach (not the
decision) of ADR-0002: the conditional-identity shim is a Phase-0
transitional step, not the end state.

## Owner directive (2026-12-12)

- `LICENSE` stays byte-identical (MIT + copyright + legal attribution).
  No legal obligation may be deleted.
- NYVORA identity must NOT remain in the source code as product identity:
  NYVORA gets its own code, module names, interfaces, and architecture.
- Create an independent, organized NYVORA folder as the primary place to
  develop the assistant and its features incrementally.
- NYVORA must not depend on running/upstream-launching NYVORA
  conditionally. NYVORA becomes the primary application.
- Keep every useful capability/integration; reuse code where needed,
  under MIT attribution, without NYVORA as product identity.
- Separate: core code / memory+data+settings / model+provider+secrets
  config / agents+skills+integrations / tests+internal docs / legal files.
- No random نقل or wholesale rename before dependency analysis; staged
  migration with tests proving original behavior after each move.
- Local only. Nothing published or pushed without owner approval.

## Measured dependency surface (2026-12-12, pre-change tree @8566fd56)

Python files tracked per top-level area: nyvora.cli 988, agent 532,
gateway 444, plugins 301, tools 277, persistence 182, tui_gateway 139,
cron 69, pm 60, terminal_backends 51, approval 42, speech 33,
acp_adapter 22, bots 20, browser 16, utils 10, providers 3, tests 9851.
Importers: nyvora.constants ← 1,790 files; nyvora.cli ← 5,214 files.
Current entry: nyvora (console script) → nyvora_bootstrap → nyvora.cli.main
(conditional shim — to be retired by this ADR).

## Target structure (proposed)

NYVORA/ (repo root; LICENSE + NOTICE unchanged at root)
  pyproject.toml      → later: name="nyvora-agent", nyvora="nyvora.cli:main"
  src/nyvora/
    cli/          (from nyvora.cli, incrementally)
    core/         (constants/paths, agent loop, prompts)
    memory/       (continuity + persistence, NYVORA-native)
    models/       (providers)
    tools/        (tools/)
    gateway/      (gateway/ + bots/)
    agents/       (plugins/ + skills)
    sandbox/      (terminal_backends/)
    integrations/ (acp_adapter/, browser/, speech/)
  compat/nyvora_shim.py   (TEMPORARY: re-export nyvora.* under old names)
Runtime data (not in git): NYVORA_HOME / ~/.nyvora (config, .env secrets,
state, memory) — code moves, data never does.
tests/nyvora/ (unit tests written per moved module) + compat tests.
.nyvora/ = internal docs/decisions/reports (existing).

## Staged migration plan (gates per unit)

1. Dependency analysis per module (importers, public surface, tests).
2. Scaffold src/nyvora + core/constants.py (NYVORA path API); prove
   path parity under a fake HOME. nyvora.constants untouched.
3. Migrate lowest-dependency units first: utils → speech → approval →
   terminal_backends → cron → persistence → tools → gateway → agent →
   nyvora.cli. Per unit: copy/adapt to nyvora.*, keep original, add
   behavior-parity test, rewire importers gradually.
4. compat shim re-exports moved units under legacy names until the last
   importer is rewired; shim deleted only at the end.
5. Entry point last: nyvora.cli:main replaces the bootstrap delegation;
   NYVORA_LAUNCHED marker and NYVORA_HOME mapping retired.
6. Delete legacy trees unit-by-unit, each gated by green unit tests +
   a naming scan scoped to that unit.
7. Gate to advance: unit tests green, scoped branding scan clean,
   one clear local commit per unit. No publishing at any stage.

## Open questions for owner

A. Layout: src/nyvora/ (proposed) vs top-level nyvora/ — ?
B. First migration unit: core/constants.py + utils smoke (proposed) — ?
C. Keep .nyvora/ as the internal-docs home, or move to docs/?

## Explicit non-goals

- No wholesale find/replace rename. No data migration/coping of user
  data. No LICENSE/NOTICE edits beyond additive attribution. No push.
