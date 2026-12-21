<p align="center">
  <img src="assets/branding/nyvora-readme-banner.png" alt="NYVORA — Your Intelligence. Your World." width="900">
</p>

# NYVORA

**Your Intelligence. Your World.**

NYVORA is a local-first personal intelligence assistant. It runs conversations, tools, memory, skills, scheduled routines, and messaging gateways under one identity and one data home (`NYVORA_HOME`, default `~/.nyvora`). Knowledge lives in your files and local stores — not inside a single chat or behind a hosted account you did not configure.

Its specialization is coordinating real digital work across AI, software engineering, autonomous agents,
computer and browser automation, system administration, cybersecurity, memory, research, business workflows,
APIs, multimodal tasks, and cloud infrastructure. NYVORA uses the providers, tools, plugins, and skills you
configure; it verifies results and reports capability limits instead of claiming work it could not perform.

![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-green?style=flat-square) ![Python](https://img.shields.io/badge/Python-3.11--3.14-blue?style=flat-square)

> **Licensing:** NYVORA AGENT's own work is licensed under the Apache License, Version 2.0. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Third-party components keep their own licenses. No hosted service, account, or download endpoint is enabled by default.

## Highlights

- **Real terminal interface** — multiline editing, slash-command autocomplete, conversation history, interrupt-and-redirect, and streaming tool output.
- **Lives where you do** — CLI, Desktop, and a messaging gateway (Telegram, Discord, Slack, WhatsApp, Signal, Email, and plugin platforms) from one runtime.
- **Learning loop** — agent-curated memory with periodic nudges, skill creation and self-improvement during use, and FTS5 session search with summarization for cross-session recall.
- **Scheduled automations** — built-in cron with delivery to any configured platform.
- **Delegation** — isolated subagents for parallel workstreams; in Desktop, choose their provider, model, and limits under Settings → Model → Subagents.
- **Runs anywhere** — six built-in terminal backends (local, Docker, SSH, Modal, Daytona, Vercel Sandbox) plus plugin backends; suitable for a laptop, VPS, or GPU host.
- **Research-ready** — batch trajectory generation and compression for training tool-calling models.

## Architecture at a glance

| Layer | Where |
| --- | --- |
| CLI / TUI entry | `nyvora` (see `nyvora --help`) |
| Agent runtime | `src/nyvora/` (canonical), `agent/` remains a compatibility mirror |
| Messaging gateway | `gateway/`, platform plugins under `plugins/platforms/` |
| Desktop app | `apps/desktop/` (Electron + renderer) |
| Web dashboard | `web/` (served by the backend; `nyvora dashboard` / `nyvora serve`) |
| Docs site | `apps/docs/content/en/` (+ `zh-Hans`) |
| Skills & plugins | `skills/`, `optional-skills/`, `plugins/`, `plugin-catalog/` |
| Data home | `NYVORA_HOME` (default `~/.nyvora`) — config, sessions, memory, skills |

## Requirements

- Python **3.11–3.14** (the PM-managed environment provisions a pinned 3.14).
- Node.js + pnpm for Desktop/Web development (versions pinned in `pm/lock.json`).
- Git, for source installs and updates.
- A model provider you configure yourself (API key or OAuth). NYVORA ships no hosted account by default.

## Install (from your own checkout)

NYVORA ships **no hosted installer download** and no official remote. Clone or copy a trusted local checkout, then activate it:

```bash
cd NYVORA
source ./activate        # Linux / macOS / WSL2 (bash/zsh)
nyvora --help
```

PowerShell (native Windows):

```powershell
cd NYVORA
.\activate.ps1
nyvora --help
```

`source ./activate` provisions the PM-managed Python environment and puts this checkout's `nyvora` command on your shell. It stops with a clear message if prerequisites are missing. For unattended installs, use `scripts/install.sh` / `scripts/install.ps1` from inside a checkout (set `NYVORA_REPO_URL` to your own fork/mirror if you need a clone source) — see [Installation](apps/docs/content/en/getting-started/installation.md).

> Windows note: if antivirus flags the bundled `uv.exe`, verify it with Astral's published attestation flow and whitelist the NYVORA `bin` **folder** (not the file hash). Details: [Troubleshooting](docs/troubleshooting.md).

## First run

```bash
nyvora setup     # provider, model, tools, gateway — interactive wizard
nyvora model     # or pick a provider/model directly
nyvora           # start chatting (CLI/TUI)
nyvora doctor    # diagnose setup problems
```

Copy `.env.example` to `~/.nyvora/.env` and fill in only the keys for providers you configured. Never commit `.env`.

## Run the interfaces

```bash
nyvora                      # CLI / TUI conversation
nyvora desktop              # build + launch the Desktop app
nyvora dashboard            # web dashboard (http://127.0.0.1:9119)
nyvora serve                # headless backend server (Desktop/remote clients)
nyvora gateway setup        # configure messaging platforms
nyvora gateway start        # run the gateway
```

## Skills and plugins

```bash
nyvora skills browse        # browse the skills catalog
nyvora skills search <q>    # search skills
nyvora plugins browse       # list curated catalog plugins
nyvora plugins install <name>
nyvora tools                # enable/disable toolsets per platform
```

NYVORA ships no hosted catalog by default; catalog URLs are operator-configured (`NYVORA_CATALOG_BASE_URL`, `NYVORA_SKILLS_INDEX_URL`, `NYVORA_PLUGIN_CATALOG_URL`).

## Configuration

- `~/.nyvora/config.yaml` — model provider/model, toolsets, gateway, profiles.
- `~/.nyvora/.env` — API keys and secrets (mode 600 recommended).
- Profiles isolate config/memory/skills per agent: `nyvora -p <name> …`.

See [`docs/configuration.md`](docs/configuration.md) and the full reference in [apps/docs/content/en/user-guide/configuration.mdx](apps/docs/content/en/user-guide/configuration.mdx).

## Development & tests

```bash
source ./activate
python -m pytest tests/<path> -q          # Python (use the project venv)
pnpm --dir apps/desktop run check          # Desktop typecheck + tests
pnpm --dir web run check                   # Web dashboard
pnpm --dir apps/docs test                  # Docs site tests
```

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the full development setup.

## Documentation map

| Topic | Where |
| --- | --- |
| Install / platforms | [`docs/installation.md`](docs/installation.md) · [full guide](apps/docs/content/en/getting-started/installation.md) |
| First chat | [`docs/quickstart.md`](docs/quickstart.md) |
| Configuration | [`docs/configuration.md`](docs/configuration.md) |
| Architecture | [`docs/architecture.md`](docs/architecture.md) |
| Troubleshooting | [`docs/troubleshooting.md`](docs/troubleshooting.md) |
| Security | [`SECURITY.md`](SECURITY.md) |
| Live command surface | `nyvora <command> --help` |

## Migrating from another agent

`nyvora setup` offers import from OpenClaw, Claude Code, Codex CLI, and Cursor (preview first; secrets only with `--migrate-secrets`). See the previous README section in git history (`git log --follow -- README.md`) for the detailed import list, or run `nyvora import-agent --help`.

## License

NYVORA AGENT's own work is licensed under the Apache License, Version 2.0 — see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Third-party components keep their own licenses. Forks/redistributions must use their own third-party OAuth clients; upstream credentials are not included or reusable.
