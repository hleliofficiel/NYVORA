# Identity Transformation Report — NYVORA AGENT

Date: 2026-12-12 · Branch: `nyvora/identity-transformation` (worktree
`/tmp/nyvora-identity`, base `60b63eb6` on NYVORA v1.0.2 `750c82d8`)
Decision: ADR-0002 (owner directive 2026-12-12)

## Product definition applied

NYVORA AGENT is an independent product built on the NYVORA foundation —
not NYVORA under a new name. In every user-facing surface of a NYVORA
launch, NYVORA is the only product identity. NYVORA remains (a) the
internal code/architecture foundation and (b) the MIT attribution in
`LICENSE`/`NOTICE`, which the license requires and which is not product
branding. Nothing was published; all changes are local.

## What was actually changed (verified by execution)

| Surface | NYVORA launch (`nyvora`) | Plain `nyvora` launch |
|---|---|---|
| Launch command | `nyvora` console script (`pyproject.toml [project.scripts]`) + repo-root `./nyvora` launcher delegating to `nyvora_bootstrap:main_for_nyvora_command` | `nyvora` unchanged |
| Data home | `NYVORA_HOME` if set, else `~/.nyvora`; mapped onto `NYVORA_HOME` only when unset (explicit `NYVORA_HOME` wins) | `~/.nyvora` (upstream) |
| Process marker | `NYVORA_LAUNCHED=1` set by bootstrap; all branding keys off it | absent |
| Banner / `--version` | `NYVORA v<version> …` | upstream presentation (legacy label) |
| CLI help | `usage: nyvora`, description `NYVORA - personal intelligence assistant…`, epilogue examples use `nyvora`, chat help `…with NYVORA AGENT` | upstream text unchanged |
| Default skin | agent name `NYVORA Agent` (user skins with own branding never overridden) | upstream default agent name |
| System-prompt identity | `You are NYVORA AGENT.` | upstream presentation unchanged on plain launch |
| Help guidance injected | NYVORA command surface + bundled skill workflows; no docs.example.invalid links | upstream guidance verbatim |
| Process title (ps/top) | `nyvora` | `nyvora` |
| README | NYVORA AGENT identity, `nyvora` install/commands, `~/.nyvora` paths; foundation credited once in a licensing note | n/a (doc) |
| Package description | `NYVORA AGENT — a personal intelligence system…` | distribution name still `nyvora-agent` (updater/MCP dependency — see Remaining) |
| Attribution | new `NOTICE` (upstream MIT + OAuth fork notice); `LICENSE` unchanged | same |

Isolation proof (fresh fake HOME, executed): `nyvora --version` created
only `~/.nyvora` (no `~/.nyvora`); `nyvora --version` in a fresh HOME
created only `~/.nyvora`. Earlier mixed-HOME observation was traced to
running plain `nyvora` in that same HOME — not a NYVORA-launch leak.

## Files created / modified / removed

Created: `nyvora_bootstrap.py`, `nyvora` (launcher), `NOTICE`,
`.nyvora/decisions/ADR-0002.md`, `tests/test_nyvora_identity.py`,
`.nyvora/reports/IDENTITY_TRANSFORMATION.md`,
`.nyvora/reports/RELEASE_READINESS.md`, `.nyvora/logs/verify-identity-2026-12-12.log`.
Modified: `.nyvora/decisions/ADR-INDEX.md`, `README.md`,
`agent/prompt_builder.py`, `nyvora.cli/_parser.py`,
`nyvora.cli/_startup_fast.py`, `nyvora.cli/banner.py`,
`nyvora.cli/main.py`, `nyvora.cli/skin_engine.py`, `pyproject.toml`.
Removed: none. No upstream runtime logic was rewritten; every code
change is conditional on the NYVORA launch marker and degrades to the
upstream string on any import failure.

## Test results (actual, 2026-12-12)

- New: `tests/test_nyvora_identity.py` — **18 passed** (direct pytest,
  Python 3.14.8): bootstrap rules, marker, parser/banner/skin/prompt
  presentation in both modes, no-`~/.nyvora`-creation check.
- Regression (nyvora mode): `test_nyvora.constants.py`,
  `test_skin_engine.py`, `test_display_nyvora_home.py`,
  `test_banner_distribution_label.py`, `test_top_level_value_flags_parity.py`
  — **116 passed, 3 skipped**.
- Live launches: `nyvora --help/--version`, `nyvora --help/--version`
  (see RELEASE_READINESS.md).
- Pre-change canonical baseline (`scripts/run_tests.sh`, same slice):
  **timed out at 900 s during pm env prep — zero test results. Not a
  pass; not claimed as one.** Phase 0 raw slice remains 187 failed /
  2718 passed (unclassified, not authoritative).

## What remains (honest backlog)

1. Distribution rename (`nyvora-agent` → NYVORA on PyPI/registry):
   deferred by ADR-0002 — updater channel, `importlib.metadata`,
   MCP client-info, Modal app name consume it. Needs its own ADR.
2. Internal identifiers intentionally kept: `nyvora_*` modules,
   `NYVORA_HOME`/`NYVORA_*` env vars, `nyvora.cli` package — renaming
   them breaks plugins/updater for zero user-visible gain.
3. Remaining NYVORA strings in non-Phase-0 surfaces: Desktop/Web UI
   branding (`apps/`), gateway service names, `install.sh/ps1` upstream
   URLs, translated READMEs, in-product docs under `apps/docs/`. These
   present upstream when their own launchers run; NYVORA-owned
   surfaces for them are future increments.
4. `package.json` name/description still upstream (Node workspace
   identity; not user-facing in a NYVORA launch).
5. Canonical full-suite baseline still unestablished (pm prep timeout);
   the 187 Phase-0 failures remain unclassified.
6. NYVORA-owned OAuth client (Google) needed before any Gemini Connect
   use — see LICENSE fork notice.
