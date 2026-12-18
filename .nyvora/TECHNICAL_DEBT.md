# Technical Debt

- Canonical test suite not yet measured end to end (see TEST_STATUS.md).
- Upstream `nyvora.state.py` and several `nyvora.constants_scratch*.py` files exist at repo root; they look like scratch/compat artifacts. Not investigated; do not delete without an audit (upstream may rely on them).
- Compat identifiers (package/module names, env vars, entrypoint names) retained pending a coordinated rename wave; see LICENSE for upstream foundation attribution.
- No NYVORA-specific CI yet; upstream CI (`.github/`) is the only gate.
