# NYVORA CLI Reference

Live sources when anything looks stale: `nyvora --help`, `nyvora <command> --help`,
https://example.invalid/docs/reference/cli-commands

### Global Flags

```
nyvora [flags] [command]        (no subcommand = interactive chat)

  --version, -V             Show version
  -z, --oneshot PROMPT      One-shot: print ONLY the final response (for scripts/pipes)
  -m MODEL  --provider P    Model/provider override for this invocation
  -t, --toolsets LIST       Comma-separated toolsets for this invocation
  --resume, -r SESSION      Resume session by ID or title
  --continue, -c [NAME]     Resume by name, or most recent session
  --worktree, -w            Isolated git worktree mode (parallel agents)
  --skills, -s SKILL        Preload skills (comma-separate or repeat)
  --profile, -p NAME        Use a named profile
  --yolo                    Skip dangerous command approval
  --tui / --cli             Force the Ink TUI / classic REPL
  --ignore-rules            Skip AGENTS.md/SOUL.md/memory/skill injection
  --safe-mode               Disable ALL customizations (troubleshooting)
  --pass-session-id         Include session ID in system prompt
```

### Chat

```
nyvora chat [flags]
  -q, --query TEXT          Single query, non-interactive
  --image PATH              Attach a local image to a single query
  -Q, --quiet               Suppress banner, spinner, tool previews
  --checkpoints             Enable filesystem checkpoints (/rollback)
  --max-turns N             Cap tool-calling iterations
  --source TAG              Session source tag (default: cli)
```
(plus the global flags above)

### Configuration

```
nyvora setup [section]      Wizard (model|tts|terminal|gateway|tools|agent)
nyvora model                Interactive model/provider picker
nyvora fallback [add|remove|list]  Fallback provider chain
nyvora config [show|edit|get|set|unset|path|env-path|check|migrate]
nyvora login / logout       OAuth sign-in / clear stored auth
nyvora doctor [--fix]       Check dependencies and config
nyvora status [--full]      Component summary (--full: every section)
```

### Tools & Skills

```
nyvora tools [list|enable NAME|disable NAME]   Per-platform toolsets (curses UI with no args)

nyvora skills list|browse|search QUERY|inspect ID
nyvora skills install ID    Hub identifier OR a direct https://…/SKILL.md URL
nyvora skills config        Enable/disable skills per platform
nyvora skills check|update|uninstall|publish PATH
nyvora skills tap add REPO  Add a GitHub repo as a skill source
nyvora bundles              Skill bundles (one /<name> alias loads several skills)
```

### MCP Servers

```
nyvora mcp add NAME (--url or --command) | remove | list | test NAME
nyvora mcp add NAME --url URL --auth oauth   Remote server with OAuth sign-in
nyvora mcp configure NAME             Toggle tool selection
nyvora mcp-serve                      Run NYVORA as an MCP server (mcp-serve plugin)
```
Details (transport, tool discovery): `references/native-mcp.md`.

### Gateway (Messaging Platforms)

```
nyvora gateway run|install|start|stop|restart|status|setup
```

20+ platforms: Telegram, Discord, Slack, WhatsApp (Baileys + Business Cloud API), iMessage (Photon — `nyvora photon setup`), Signal, Email, SMS, Matrix, Mattermost, Teams, LINE, SimpleX, ntfy, Google Chat, Home Assistant, DingTalk, Feishu, WeCom, Weixin, API Server, Webhooks. Open WebUI connects via the API Server adapter. Most adapters ship under `plugins/platforms/`.
Docs: https://example.invalid/docs/user-guide/messaging/

### Sessions

```
nyvora sessions list|browse|rename ID TITLE|delete ID|export OUT|prune|stats
```

### Cron / Webhooks

```
nyvora cron list|create SCHED|edit ID|pause|resume|run ID|remove|status
    Schedules: '30m', 'every 2h', '0 9 * * *', ISO timestamp
nyvora webhook subscribe NAME|list|remove NAME|test NAME
```
Webhook payloads/routes: `references/webhooks.md`.

### Profiles

```
nyvora profile list|create NAME (--clone|--clone-all|--clone-from)|use|show|delete
nyvora profile rename A B | alias NAME | export NAME | import FILE
nyvora profile migrate-identity A B   Retry a completed rename's session/routing identity migration
```

### Credentials & Pools

```
nyvora auth                 Interactive credential manager
nyvora auth add [PROVIDER]  Add OAuth or API-key credential (nous, openai-codex, qwen-oauth, …)
nyvora auth list|remove P IDX|reset PROVIDER|status
```
Multiple credentials per provider form a pool that rotates automatically and skips exhausted keys.

### Other

```
nyvora desktop / gui        Native desktop app
nyvora dashboard            Web admin panel + embedded chat (--stop / --status)
nyvora proxy                OpenAI-compatible local proxy backed by an OAuth provider
nyvora portal               Quick setup / sign in via NYVORA Portal
nyvora kanban <verb>        Multi-agent work-queue board
nyvora project              Named multi-folder workspaces (see references/projects-and-folders.md)
nyvora skin list|use|set    Switch/tweak skins (see references/themes.md)
nyvora pets <verb>          Pet mascots (see references/petdex.md)
nyvora memory setup|status|off|reset   Memory provider
nyvora secrets bitwarden|onepassword   External secret stores
nyvora moa                  Mixture-of-Agents slots
nyvora hooks / security / backup / import / checkpoints / console
nyvora logs [-f] [errors]   View agent/error logs
nyvora send                 One-off message through a gateway platform
nyvora pairing / plugins / insights / journey / computer-use
nyvora acp                  ACP server (IDE integration)
nyvora completion bash|zsh|fish
nyvora update / uninstall
```

Plugin- and provider-supplied subcommands (e.g. `nyvora photon setup`) only appear once their plugin is installed/active. Importing from OpenClaw, Claude Code, Codex CLI or Cursor (`nyvora import-agent <agent>`, plus the older `nyvora claw migrate|cleanup`) comes from the `agent-importers` plugin; a fresh `nyvora setup` that finds one of those agents offers to install it.

### Where to Find Things

| Looking for... | Location |
|---|---|
| Config options | `nyvora config edit` · [Configuration docs](https://example.invalid/docs/user-guide/configuration) |
| Tools / toolsets | `nyvora tools list` · [Tools reference](https://example.invalid/docs/reference/tools-reference) |
| Skills catalog | `nyvora skills browse` · [Skills catalog](https://example.invalid/docs/reference/skills-catalog) |
| Provider setup | `nyvora model` · [Providers guide](https://example.invalid/docs/integrations/providers) |
| Env variables | `nyvora config env-path` · [Env vars reference](https://example.invalid/docs/reference/environment-variables) |
| Gateway logs | `~/.nyvora/logs/gateway.log` (or `nyvora logs`) |
| Sessions | `nyvora sessions browse` (reads state.db) |
