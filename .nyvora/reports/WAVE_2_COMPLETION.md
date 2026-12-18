# ADR-0003 Wave 2 Completion Report (2026-12-12)

All wave units migrated to real NYVORA implementations under
`src/nyvora/core/`, each with a conditional compat shim in the legacy
module (original bodies retained; isolated stages byte-identical).
Nothing deleted. Nothing published. All work local in `NYVORA/`.

| Unit | NYVORA home | Legacy shim | Key verification |
|---|---|---|---|
| 1 constants path set | core/home.py | conditional rebind + state bridge + seam | 271 passed slice; isolated fallback |
| 2 nyvora.scope | core/scope.py | conditional rebind (same ContextVar) | 173 combined |
| 3 nyvora.dir_acl | core/dir_acl.py | conditional rebind + seams + _granted sync | 256 combined |
| 4 constants remainder | core/{platform,runtime_env,security,reasoning,paths_misc}.py | conditional rebinds | 208 + 215 slices |
| 5 nyvora.bootstrap | core/bootstrap.py | conditional rebind; PM/compat bridges | standalone proof; 313 combined |
| 6 nyvora.timeutil | core/time.py | conditional rebind; frozen seam | DST/frozen; 602 combined |
| 7 nyvora.yaml_io | core/yaml_io.py | conditional rebind; factory seam | security suites; 558 combined |
| 8 nyvora.state facade | core/state.py | conditional rebind; reaper seams | safety suites; 254 combined (+1 pre-existing removal guard) |
| 9 nyvora.logging_setup | core/logging_setup.py | conditional rebind + scalar bridge + seams | redaction/rotation; 536 combined (+1 pre-existing async) |

Progress: **8/8 wave units** (see PROGRESS.md ledger for the computed
denominator and per-unit evidence). utils remains a separate,
owner-gated wave. The persistence engine (behind state bridges) and
the redaction engine (behind logging bridges) are the next documented
candidates, in that dependency order.

Method (proven across units): analyze→record in PROGRESS→baseline→
faithful move→conditional compat→seams only where measured patches
require them→importer/closure/neutral suites→standalone proof→
per-unit report+commit. Every regression found was root-caused and
fixed in the same unit; pre-existing failures are A/B-proven and
documented, never hidden.
