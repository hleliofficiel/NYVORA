# NYVORA Migration Roadmap (post-audit recommendation, 2026-12-12)

Audit-only deliverable: a proposed sequence for owner approval.
**Nothing here is authorized yet.** Priorities weigh dependency
order, risk to user data/behavior, feature impact, and testability
(the proven per-unit method: analyze→baseline→move→conditional
compat→seams→suites→standalone→report).

## Step 0 — P0 fix (blocking, do first, tiny)
Rename `core/platform.py` (and preemptively `core/time.py`) off
stdlib names; audit every shim's sys.path insertion (insert-first
is the hazard). Add a boot-path regression test: after full
bootstrap, `import platform`/`import time` bind stdlib, and
`./nyvora --help` exits 0 in a fresh HOME. Owner approval needed
(bugfix wave, not a migration). Until this lands, no e2e claim is
honest and no later step can be verified end-to-end.

## Step 1 — `persistence` engine (highest data risk, enables Tier-2 closure) — **DONE/CLOSED (identity), 2026-12-13**
Persistence Identity CLOSED by owner approval; `_persistence_identity.py` FROZEN (edit only on proven defect); no CRE in production. Evidence: identity lifecycle+hardening green (19 hardening incl. 100-thread stress + BCI), spot-checks PASS on Python 3.11.17/3.12.15/3.13.5/3.14.8, Cron probe 9/9 both orders, entrypoints `--help` exit 0, workers canonical/alias identity PASS (cwd NYVORA and /tmp). Initial regression verdict by names (11-file/143-test scope): FIXED 8, PERSISTENT 29 gateway async, NEW 1 (T3) — all 30 then resolved 2026-12-13 by the T1 env fix alone (`pytest-asyncio==1.4.0` installed into `.venv` via `uv pip`; zero code/test/config changes, no test weakening). Final regression: 143 passed / 0 failed / 2 errors; name-diff FIXED 37/37, NEW 0, PERSISTENT 0 (baseline 37F/383P/2E, scope 143 vs 422). T4 baseline-error-identity stays a documented limitation (the 2 remaining errors are the named `test_web_host_terminal_persistence` x2, pre-existing). Original rationale retained below.
Why first among migrations: `core/state.py` facade is native and
its safety contract is already pinned by parity tests; user data
(session stores) is the asset everything else serves. Sub-units in
dependency order: sqlite_support/storage helpers → sqlite state
core (WAL, locks, repair/quarantine) → assembly → conversations/
search/maintenance. Testability: excellent (hundreds of existing
tests + facade parity). Risk managed by the same conditional-shim
pattern; isolated-stage fallbacks preserved.

## Step 2 — `agent.redact` engine (security-critical, small surface) — **NEXT (not started/current; discovery parked, decision A-vs-B finder pending owner)**
~20 modules but a narrow contract (formatter, policy, vault
values) already proven at the logging boundary. Migrating it makes
"secrets never reach disk" NYVORA-owned end-to-end. High value,
bounded risk; do after persistence because logging tests lean on
the (by then native) state/time/yaml stack.

## Step 3 — `utils` (owner-gated, 479 importers)
Small file count (10), big re-export seam (397 files). The four
foundation-importing modules ride on already-native core (home,
dir_acl) — by Step 3 those bridges vanish. Do the re-export layer
last within the unit, per-module, as originally planned.

## Step 4 — CLI surface (`nyvora.cli` in slices, the long pole)
Highest impact, highest risk — slice by blast radius:
(a) config loading/effective-config readers (already bridged from
time/logging/state) → native config core;
(b) parser + command dispatch (nyvora-owned entry already exists);
(c) update system + PM activation gate (pm/) — the bootstrap
bridges point here; (d) plugin runtime; (e) session/export helpers.
Each slice keeps the conditional compat. The `nyvora` command
remains untouched throughout (ADR-0002).

## Step 5 — Feature areas in dependency order
agent core loop → providers (profiles/routing ride agent) →
tools/terminal_backends → gateway/bots → cron → tui_gateway/ACP →
apps/web/docs branding+ownership. Skills/plugins content migrates
with their loaders, not before.

## Explicitly deferred / owner decisions
- Distribution rename (`nyvora-agent` → nyvora) + NYVORA release
  channel + git remote: owner decision (ADR-0002 open item).
- Bridge/shim deletion: only per-area, after importers rewire and
  parity passes — never as a cleanup sweep.
- Canonical-runner timeout: infra fix (pm env) before any
  "full suite green" claim; direct-pytest slices remain the
  interim evidence standard, stated openly.

## Safest next sequence (recommendation)
**Step 0 (P0 fix) → Step 1 persistence → Step 2 redact → Step 3
utils → Step 4 CLI slices → Step 5 features.** Rationale: removes
the operability blocker first, closes the two engine bridges that
security/data guarantees depend on while their facades are fresh,
then attacks the boot chain with every lower layer already native.
Each step is independently revertible (conditional shims), locally
committable, and verifiable with existing suites.

*Status update 2026-12-13: Step 1 persistence = DONE/CLOSED (identity, frozen). Regression lane DONE — T1/T2/T3 resolved by the `pytest-asyncio==1.4.0` env fix only (zero code/test/config changes, no test weakening); final 11-file regression 143 passed / 0 failed / 2 errors, name-diff FIXED 37/37, NEW 0, PERSISTENT 0. Step 2 `agent.redact` = NEXT (not started/current; discovery parked, decision A-vs-B finder pending owner). T4 = documented limitation (remains, not active work).*


## Step 3 — `utils` — **DONE (2026-12-13)**
Verbatim move to `src/nyvora/utils/` behind legacy-canonical `_utils_identity` finder; `machine_name` pre-step in `nyvora.core.platform_detect`; baseline 804P/13S/0F reproduced. See `.nyvora/TEST_STATUS.md` Run Q.
