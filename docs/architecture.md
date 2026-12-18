# NYVORA architecture

> Canonical deep-dives: [`apps/docs/content/en/developer-guide/architecture.md`](../apps/docs/content/en/developer-guide/architecture.md)
> and the internal engineering notes under `.nyvora/architecture/` (maintainer-facing).

- **Runtime:** canonical implementation in `src/nyvora/`; the top-level `agent/`
  tree is a compatibility mirror kept in sync for legacy imports.
- **Interfaces:** CLI/TUI (`nyvora`), Desktop (`apps/desktop/`), web dashboard
  (`web/`, served by `nyvora dashboard` / `nyvora serve`), and the messaging
  gateway (`gateway/` + `plugins/platforms/`).
- **State:** everything user-facing lives under `NYVORA_HOME` (default
  `~/.nyvora`): `config.yaml`, `.env`, `auth.json`, sessions (`state.db`),
  memory, skills, plugins, logs, backups.
- **Extensibility:** skills (`skills/`, `~/.nyvora/skills/`), plugins
  (`plugins/`, `~/.nyvora/plugins/`), MCP servers, terminal backends, and
  model providers are configuration-driven; plugins/skills run in-process —
  review before installing third-party code (see [`SECURITY.md`](../SECURITY.md)).
