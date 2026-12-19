# Release Readiness Report — NYVORA AGENT (Phase 0 identity)

Date: 2026-12-12 · Verdict: **NOT READY TO PUBLISH** — local-only,
pending owner approval and the blockers below. Nothing was pushed or
uploaded.

## Directory structure (actual)

Repo root (NYVORA checkout): upstream NYVORA tree unchanged in layout
(`agent/`, `nyvora.cli/`, `gateway/`, `plugins/`, `providers/`, `pm/`,
`tools/`, `apps/`, `tests/`, …) plus the NYVORA layer:

- `nyvora_bootstrap.py` — NYVORA env/home resolution + `nyvora` entry point
- `nyvora` — repo-root launcher (mirrors `./nyvora`)
- `NOTICE` — upstream attribution (MIT + OAuth fork notice)
- `.nyvora/` — product knowledge base: state, roadmap, architecture,
  agents, specs, decisions (ADR-0001/0002), handoffs, **reports/**,
  **logs/** (verification evidence)
- `NYVORA_RESUME.md`, `CHANGELOG.md` — recovery entrypoint / changelog

## Release staging verification

- Tracked secret-like files (`.env`, `auth.json`, `config.yaml`, `*.pem`,
  `*.key`): **none** (`git ls-files` scan).
- Ignored and untracked (never staged): `.venv/`, `__pycache__/`,
  `nyvora.agent_compat.egg-info/`, `.nyvora/logs/` (local evidence),
  any `~/.nyvora` / `~/.nyvora` runtime data (outside the repo).
- `.nyvora/` tracked docs contain no secrets; the owner Telegram id in
  `PROJECT_ID.md` is a project-owner reference, not a credential
  (remove if the owner prefers).
- Staging rule for any future release: stage from a clean checkout of
  the NYVORA branch only; exclude `.venv`, caches, logs, and every
  data-home artifact; re-run the tracked-secret scan on the staged set.

## Configuration & model isolation

- NYVORA launch: config (`config.yaml`), secrets (`.env`), state
  (`state.db`), profiles, skills, cron all resolve under
  `get_nyvora_home()` = `NYVORA_HOME` (default `~/.nyvora`), verified by
  execution (`get_config_path()`/`get_env_path()` under a fake HOME).
- Explicit `NYVORA_HOME` always wins (operator override, ADR-0002).
- Plain `nyvora` launch: untouched upstream (`~/.nyvora`).
- Model/provider config follows the same home (`model:` section of the
  active `config.yaml`); NYVORA adds no provider layer yet
  (`.nyvora/MODEL_INDEPENDENCE.md`, Phase 1). A model switch cannot
  touch NYVORA data by construction — it lives in the home, not the model.

## Installation & startup (verified by execution, 2026-12-12)

- Env: Python 3.14.8 via uv (`.venv`); host 3.13.5 is incompatible with
  the lockfile — documented, resolved via uv user-level install.
- `nyvora` (console script wired in `pyproject.toml`; repo-root `./nyvora`
  launcher verified): `--help` → `usage: nyvora …`, NYVORA description +
  epilogue; `--version` → `NYVORA v1.0.2+2.g60b63eb.dirty …`.
- `nyvora` (same tree, no marker): `--help`/`--version` byte-identical
  upstream presentation (`NYVORA Agent v…`).
- Fresh-HOME isolation: `nyvora` created only `~/.nyvora`;
  `nyvora` created only `~/.nyvora`.

## Tests

See IDENTITY_TRANSFORMATION.md §Test results. Summary: 18 new identity
tests passed; 116-test nyvora-mode regression slice passed (3 skipped);
pre-change canonical baseline timed out in pm prep (no results — not a
pass); Phase-0 raw slice 187F/2718P remains unclassified.

## License / attribution / compatibility

- `LICENSE`: MIT © 2025 Nous Research for the Hermes Agent foundation,
  including the upstream Google OAuth fork notice. Do not remove the
  upstream copyright or permission notice from distributions containing
  substantial upstream code.
- `NOTICE`: distinguishes NYVORA Agent identity and its original MIT-
  licensed contributions from the upstream foundation and bundled
  third-party components; component licenses and notices remain applicable.
- `pyproject.toml`: license metadata is MIT and `license-files` includes
  `LICENSE`; package metadata identifies NYVORA Agent.
- Compatibility kept deliberately: `nyvora` command, `NYVORA_HOME`,
  `NYVORA_*` envs, `nyvora-agent` distribution name — updater, plugins,
  MCP, Modal depend on them. NYVORA identity is layered via the launch
  marker, so upstream mergeability is preserved.

## Blockers before uploading to our own repository

1. Owner approval (explicit) — nothing published yet, by design.
2. Canonical test baseline: make `scripts/run_tests.sh` complete
   (pm prep timed out at 900 s); classify the 187 Phase-0 failures.
3. Decide distribution/repository name + registry identity (ADR-0002
   open item); set the NYVORA git remote (origin currently points at
   ExampleOrg upstream — must never push there).
4. Remove or confirm the owner Telegram id in `.nyvora/PROJECT_ID.md`.
5. NYVORA-owned Google OAuth client if Gemini Connect is ever used.
6. Remaining upstream-branded surfaces (Desktop/Web, service names,
   installers, translated READMEs) — schedule as NYVORA increments or
   consciously defer in the release notes.
7. Fresh-clone smoke test from the staged tree (install → `nyvora
   --help` → first run in an empty HOME) on a clean machine/user.

## Exact next steps (in order)

1. Owner reviews this report + IDENTITY_TRANSFORMATION.md.
2. Merge `nyvora/identity-transformation` into the NYVORA tree locally
   (already prepared in the dedicated NYVORA folder; no remote push).
3. Run the canonical suite in chunks; classify the 187 failures;
   update `.nyvora/TEST_STATUS.md` with executed results only.
4. ADR-0003: distribution/repository rename + remote setup.
5. Stage a clean release candidate per the staging rule above;
   re-scan for secrets; fresh-HOME smoke test.
6. Publish only on explicit owner approval.
