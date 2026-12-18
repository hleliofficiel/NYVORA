# Logging Migration Report (ADR-0003 wave 2, unit 9 — final wave unit, 2026-12-12)

Scope per owner approval: `nyvora.logging_setup` only. No persistence, no
utils, no deletions, no push.

## Changed files
- Created: `src/nyvora/core/logging_setup.py` (1,094 lines) — real
  NYVORA implementation (faithful move; home helpers now NYVORA's).
- Modified: `nyvora.logging_setup.py` — original bodies + conditional rebind
  tail + scalar-state bridge for `_logging_initialized`/`_fallback_warned`.
- Created: `tests/nyvora/test_logging_parity.py` (7 tests).
- Docs: PROGRESS.md analysis + this report + TEST_STATUS Run N.

## Dependency graph
- Direct: stdlib logging stack; `nyvora.core.home` path helpers
  (migrated unit 1/4). 45 importing files.
- Lazy bridges (documented): `agent.redact.RedactingFormatter` +
  `resolve_profile_policy` (the redaction engine — future unit);
  `nyvora.cli.config_effective/backend` config reads;
  `nyvora.cli.config.is_managed` (handler perms); home-override
  set/reset in the profile router (now via migrated home names in
  the legacy surface — same objects).
- Patch seams preserved: setup_logging/_add_rotating_handler/
  drain_log_queue/enable_profile_log_routing (same objects),
  _new_file_handler, named_profile_is_deleted, _monotonic,
  _logging_initialized (scalar bridge). Handler emit patch
  (test_nyvora.logging_setup) works because the class object is shared.

## Security (executed)
- Secrets/tokens in log args and URL query params redacted on disk
  (sk-live keys, password=) — verified native + legacy + standalone.
- Detached stdio redaction proxy preserved (`redact_detached_stdio`).
- logs/ dir owner-only (0700 policy via mkdir_under_home).
- Rotation: agent 5MB×3 (configurable), errors 2MB×2, gateway 5MB×3,
  gui 10MB×5 — verified backup bounds.
- Logging failures never crash callers (handler errors contained;
  flush/drain exercised under forced failure).
- Terminal injection: untrusted content round-trips as readable text
  through the redacted sink; control-char policy stays the redactor's
  (documented contract, tested).
- Pre-existing failure (unchanged before/after): aiohttp async test
  needs pytest-asyncio, absent in this env.

## Tests (executed)
- BEFORE: logging suites 379 passed / 4 skipped / 1 pre-existing.
- AFTER combined (parity + legacy logging + package names + isolation
  + profile scope + redact + acp redaction + constants + home/state
  suites + closure + neutral): **536 passed, 7 skipped, 1 pre-existing**.

## Remaining NYVORA bridges (logging)
1. Redaction engine (`agent.redact.*`) — future unit.
2. Effective-config readers + `is_managed` (nyvora.cli.config).
3. Legacy name surface via shim (45 importers) until rewired.
No other coupling: queue, handlers, routing, rotation, stdio, session
context are NYVORA's implementation.

## Known limitations / risks
- Redaction depth is exactly the engine's (bridge 1) — parity proven,
  depth not expanded in this unit.
- Windows CLH/portalocker paths exercised only via the windows-marked
  suites (skipped on Linux, unchanged).
- Canonical full suite still direct-pytest slices (pm timeout).
