# Changelog

## 0.1.0-phase0 — 2026-12-11 (unreleased)
- Added `.nyvora/` engineering knowledge base (state, roadmap, decisions, architecture, agent contracts, specs, handoffs).
- Added ADR-0001 (foundation decision).
- No changes to NYVORA runtime code yet.

## 0.1.1-phase0-identity — 2026-12-12 (unreleased, local only)
- ADR-0002: NYVORA AGENT is the sole user-facing identity; NYVORA kept as internal MIT foundation (`LICENSE` unchanged, new `NOTICE`).
- Added `nyvora` console command + repo-root `./nyvora` launcher (`nyvora_bootstrap.py`): `NYVORA_HOME` / `~/.nyvora` data home, mapped onto `NYVORA_HOME` only when unset.
- Conditional NYVORA presentation on `nyvora` launches: banner/version, CLI help (prog/description/epilogue/chat), default skin name, system-prompt identity + help guidance, process title, README, package description. Plain `nyvora` launches unchanged.
- Added `tests/test_nyvora_identity.py` (18 passed) and `.nyvora/reports/` (identity + release-readiness).
- Not published. Distribution rename deferred to ADR-0003.

## 0.1.2-phase0-adr0003 — 2026-12-12 (unreleased, local only)
- ADR-0003 accepted: staged restructure to NYVORA-owned source under `src/nyvora/`.
- Constants path set MOVED (real implementation) to `src/nyvora/core/home.py`; `nyvora.constants` is now a compat shim re-exporting the same callables/state (scalar slots bridged via module subclass).
- Added `tests/nyvora/test_home_parity.py` + `test_state_sync.py`. Verification: 271 passed / 3 skipped (parity+sync+identity+constants+importer slices). Live `nyvora` behavior unchanged.
- Report: `.nyvora/reports/CONSTANTS_MIGRATION.md`. Not published; utils untouched.
