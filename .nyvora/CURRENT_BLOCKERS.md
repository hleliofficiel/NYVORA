# Current Blockers

## Active recovery blockers — 2026-12-13

- Cron closure remains pending: three reviewer schedules require deterministic regression verification and the full canonical Cron slice must finish after repairs. Initial random rounds are insufficient evidence.
- Shared migrated CLI resource-root calculation prevents bundled plugin/platform discovery and locale loading; repair in progress.
- **Resolved in recovery:** full delegated-schema file passes 21/21 and fresh checkout ACP check exits 0 using a persistent PM-built sidecar activated by a venv .pth file. A venv rebuild must restore activation or install the ACP extra through PM. See runtime REPORT.md.
- Live external-link audit found renamed repository/plugin addresses returning 404 and service domains failing DNS. Authoritative publication destinations are needed before release; never invent endpoints or push to the upstream remote.
- Earlier full-suite baseline and documented historical limitations below remain distinct from this recovery slice.

## Earlier tracked blockers

1. **Canonical test baseline not established.** `scripts/run_tests.sh` on the tests/agent + tests/plugins slice exceeded the 20-minute window (killed). Full-suite runtime unknown.
2. **187 failures** in a raw-pytest run of `tests/agent/test_context_compressor.py tests/plugins` (2718 passed, 9 skipped, 17 deselected). Not yet classified as env vs. upstream regression. Raw pytest bypasses the per-file isolation of the canonical runner, so this number is not authoritative.
3. **Host Python is 3.13.5**; lockfile requires 3.14. Resolved by installing 3.14.8 via uv (user-level, no system changes).
4. ~~Owner's rename scope not yet confirmed~~ **Resolved 2026-12-12** by ADR-0002: NYVORA is the sole user-facing identity; `nyvora` command; `NYVORA_HOME` home. Distribution rename deferred to ADR-0003.
5. **Publication blocked by design:** no NYVORA remote configured (origin still points at NousResearch upstream — never push there) and no owner publish approval yet. See `.nyvora/reports/RELEASE_READINESS.md`.
6. **Canonical runner pm prep timeout** (900 s, zero results on the identity slice) — chunked runs still required before any green-baseline claim.
7. **Compat seam retirement:** `home.py` internal calls resolve patched legacy names through `nyvora.constants` (`_via_compat`); retire as tests/importers rewire to `nyvora.core.*`. Also: module-`__class__` state bridge in `nyvora.constants` — revisit only if a simpler mechanism is measured.
8. ~~**(T1) pytest-asyncio missing in `.venv`**~~ **Resolved 2026-12-13 (regression lane):** `pytest-asyncio==1.4.0` (exact version in `pyproject.toml` `[dependency-groups].dev`) installed into `.venv` via `uv pip`; import verified 1.4.0. SOLE cause of all 30 async failures (error: `async def functions are not natively supported`). Zero production code/test/config changes by the fix lane; no test weakening. Persistence Identity itself is CLOSED — not a blocker here.
9. ~~**(T2) Gateway async failures, 29 persistent** (discord 2, model-switch 3, vision 24)~~ **Resolved 2026-12-13 by T1:** per-file after-fix discord 2 passed, model_switch 23 passed, vision 28 passed. Classification: (a) env/config.
10. ~~**(T3) `test_api_bind_failure_unwinds_control_db_and_reservation`** (`tests/gateway/test_normal_runtime_boot.py`): NEW failure~~ **Resolved 2026-12-13 by T1:** PASS single + in-file (normal_runtime_boot 2 passed). Classification: (a) env/config.
11. **(T4) Documented limitation — Baseline 2E identities unrecoverable:** baseline recorded 2 unnamed errors (totals 37F/383P/2E, scope not recoverable) vs this run's 2 named errors (`test_web_host_terminal_persistence` x2) — identity unprovable, do not claim a match. Future baselines must capture full `-q` redirect incl. ERROR lines. (Stays as a documented limitation, not active work.)
