# NYVORA Independence & Feature-Preservation Audit (2026-12-12)

Audit-only assignment. No migration, deletion, bridge removal, push,
or publication performed. All findings are measured on HEAD
`91564536` (branch `nyvora/phase-0-foundation`).

## Executive verdict

NYVORA is **not yet an independently operable product**. Wave 2 gave
it native implementations of 8 foundation core modules
(`src/nyvora/core/`, 5,988 lines) behind conditional compat shims —
real progress, library-level. But the shipped product still boots
through `nyvora.cli.main`, and a **P0 regression introduced by this
wave currently breaks `nyvora --help` / `nyvora --help` entirely**
(see §3). Affected capabilities remain preserved in source;
operability does not. Do not start Wave 3 before the P0 fix.

## 1. Git & migration integrity (verified)

- Branch `nyvora/phase-0-foundation`, working tree clean, HEAD
  `91564536`. Recent history is linear, per-unit, scoped (see
  `git log --oneline -12` in the audit transcript).
- `git stash list`: exactly one stash — `pre-merge phase0 leftovers
  (superseded by 8566fd56)` touching only
  `.nyvora/decisions/ADR-INDEX.md`. Its content is already in
  committed form (ADR-0002 row present); it is recoverable and was
  **preserved, not dropped**. (During this audit a stash-pop probe
  briefly conflicted ADR-INDEX.md; resolved by keeping the committed
  ADR-0001/0002/0003 rows verbatim — verified no content loss.)
- LICENSE: byte-identical to upstream base `750c82d8` (empty diff).
  NOTICE: present (30 lines), MIT attribution + Google OAuth fork
  warning intact.
- Remotes: only `origin` → ExampleOrg upstream. No pushes, no
  publications, no new repositories. Package distribution name still
  `nyvora-agent` (deliberate; updater/metadata consumers).

## 2. Dependency census (measured, tracked .py)

Legacy Python surface: **3,836 files / 1,261,123 lines** outside
tests and `src/`. NYVORA-native: **12 files / 5,988 lines** in
`src/nyvora/core/`. Native coverage ≈ **0.5% of product lines**.
Importer counts (files importing each area):

| Area | Importers | NYVORA core bridges |
|---|---:|---|
| nyvora.cli | 5,957 | 9 files (lazy: config_effective/backend, is_managed, session export, chat help) |
| agent (core loop) | 3,415 | 6 hits (redact formatter/policy, compressor kw-check) |
| gateway | 3,425 | 1 (media root via state facade) |
| persistence | 2,859 | 1 (whole storage engine behind state facade) |
| tools | 1,343 | 0 |
| nyvora.agent_compat (compat pkg) | 209 | 3 (bootstrap PM compat install) |
| plugins | 823 | 0 |
| pm (activation) | 609 | 3 lazy (environments venv/site-packages) |
| utils | 479 | 0 |
| cron | 376 | 0 |
| approval | 321 | 0 |
| session_rules | 301 | 0 |
| agent.redact | 256 | 2 lazy (logging) |
| tui_gateway (+acp) | 1,096 (+159) | 0 runtime |
| providers (model) | 170 | 0 |
| speech / bots / browser / terminal_backends | 126 / 127 / 73 / 766 | 0 runtime (1 peek) |

Classification: **native** = the 12 core files (home/scope/dir_acl/
platform/runtime_env/security/reasoning/paths_misc/bootstrap/time/
yaml_io/state facade/logging_setup). **Legally reused upstream** =
everything else under MIT (LICENSE unchanged) — not "copied
deception" but not NYVORA-owned either. **Temporary bridges** =
the conditional rebinds/seams documented per unit. **Hidden runtime
dependencies** = the full boot chain: `nyvora_bootstrap` →
`nyvora.cli.main` → ~1,000 nyvora.cli modules → agent/gateway/tools
→ persistence/pm/redact. **Not migrated** = §4 of the matrix.

## 3. CRITICAL FINDING P0 — `--help` broken by module shadowing

Executed evidence (fresh HOME, clean env):
- `./nyvora --help` and `./nyvora --help` **crash**:
  `nyvora.cli/config.py:85 AttributeError: module 'platform' has no
  attribute 'system'`.
- `--version` works (`NYVORA v1.0.2+19.g9156453`), because the parser
  short-circuits version before the config import chain diverges.
- A/B proof: at `bc5b0ef5` (pre-platform-unit) `--help` is green;
  at HEAD it is broken. Introduced by `80327a3a`.
- Mechanism: the compat shims insert `src/` at `sys.path[0]`. Nothing
  imports stdlib `platform` before `nyvora.cli/config.py:17`, so
  `import platform` resolves to `src/nyvora/core/platform.py`
  (NYVORA's, no `.system`). Same hazard exists for other stdlib
  names used inside core (`time.py` vs stdlib `time` — currently
  masked by import order, equally fragile).

This is **not** fixed here (audit-only). Recommended fix (needs
approval): move the two shadowing modules off stdlib names
(e.g. `core/platform_detect.py`, `core/timeutil.py`) OR stop putting
`src/` first (append + rely on package import), with a regression
test asserting `import platform` after full bootstrap still binds
stdlib. Effort: small. Risk if unfixed: every real CLI invocation
path except `--version` is dead — **this blocks any independence
claim and any Wave-3 start**.

## 4. End-to-end independence probes (executed)

| Path | Result | Depends on |
|---|---|---|
| `nyvora --version` | ✅ NYVORA-branded | nyvora_bootstrap only |
| `nyvora --help` | ❌ crash (P0) | nyvora.cli.main |
| `nyvora doctor/config` | ❌ crash (same P0 chain) | nyvora.cli |
| Bootstrap core (nyvora.core.bootstrap) | ✅ standalone-proven | stdlib only |
| Home isolation (~/.nyvora vs ~/.nyvora) | ✅ proven (fresh-HOME tests) | core.home + shims |
| NYVORA logging standalone | ✅ redaction proven | core.logging_setup (+ redact bridge live) |
| NYVORA state facade standalone | ✅ sessions/ isolation proven | core.state (+ persistence engine live) |
| Agent run / tools / skills / gateway / providers | ⚠️ preserved in source; **not exercised end-to-end in this audit** (no credentials; boot path currently blocked by P0) | nyvora.cli + agent + gateway + plugins |

Honest boundary: no claim is made that a full agent turn works
today. The boot chain is nyvora.cli.main by design (ADR-0002), and
P0 currently severs it.

## 5. Security & data integrity (audit findings)

- **Secrets**: tracked tree contains no `.env`/`auth.json`/*.pem/
  *.key (previous scans + this audit's staged-diff check). Log
  redaction proven on disk (logging unit). Detached stdio redacted.
- **Profile isolation**: homes resolved via migrated core.home;
  cross-home transcript bleed tested absent (state parity).
  Explicit `NYVORA_HOME` still wins by design (compat) — under
  `nyvora` launches `NYVORA_HOME`/`~/.nyvora` default.
- **Permissions**: logs/ and home dirs owner-only policy (0700)
  via migrated helpers; dir_acl migrated with grants/seams tested.
- **Recovery**: corrupt state.db quarantined aside byte-identical
  (never deleted) — engine behavior preserved behind facade.
- **Concurrency**: queue-listener logging, writer mutex semantics
  in persistence engine (unmodified), scope ContextVar shared.
- **Risks**: (a) P0 shadowing also threatens any future stdlib-name
  collision in core; (b) 1,940 importer files still bind legacy
  module objects through shims — bridge removal must remain
  per-area, never global; (c) `pm` activation gate still inside
  nyvora.cli — NYVORA standalone proofs bypass it, product boots
  do not; (d) canonical test runner (pm-based) times out in this
  env — all "green" claims are direct-pytest slices, stated as such.

## 6. Evidence-based progress (supersedes wave-era percentages)

- Wave-2 units with native implementation + compat: **8/8 modules**.
- Product independence by lines: **5,988 / 1,267,111 ≈ 0.5%**.
- Product operability today: **blocked (P0)** for all paths beyond
  `--version`; library-level (importable/tested) for migrated core.
- Capability preservation in source: **100% retained** (nothing
  deleted; see matrix). Capability *independence*: only the
  migrated-core subset, and even that rides the shim path in
  product boots.

Unverified functionality is **not** counted as migrated anywhere
in this audit or in PROGRESS.md.


## Addendum (2026-12-12, later same day): P0 repaired under owner authorization
Root cause refined by live tracing: `core/bootstrap.py` `_root`
used `.parent` (pre-move location semantics), planting
`src/nyvora/core` on sys.path at import; first bare
`import platform` then bound NYVORA's module. Fix (permanent):
root anchor corrected to `parents[3]`, and the two stdlib-colliding
core modules renamed (`platform_detect.py`, `timeutil.py`) with
legacy dotted-name aliases preserved. Verified: `nyvora --help`
and `nyvora --help` exit 0 from fresh HOMEs and foreign cwd;
stdlib platform/time intact after the full shim chain; sweep
285 passed / 7 skipped / 1 pre-existing. Full evidence:
reports/P0_IMPORT_COLLISION_REPAIR.md. Operability blocker lifted;
independence itself unchanged (boot still via nyvora.cli.main).
