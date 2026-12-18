# System Architecture (NYVORA upstream v1.0.2, as audited)

Source-verified from the repo (not from old docs):
- **Core facade:** `run_agent.py` → `AIAgent`, assembled from mixins in `agent/` (`agent_init.py`, `conversation_loop.py`, `turn_*.py`, `client_lifecycle.py`, `session_persistence.py`, `compression_facade.py`). Documented in `agent/AGENTS.md`.
- **Narrow-waist principle (upstream, from root AGENTS.md):** core stays small; capability goes into plugins, skills, or CLI commands. Every core tool is sent on every API call, so new core tools have a high bar.
- **Prompt-caching invariant (upstream):** do not mutate past context or rebuild the system prompt mid-conversation. Only context compression may rewrite history. NYVORA must respect this.
- **Entry points:** `cli.py` (CLI), `nyvora` launcher script, `tui_gateway/` (TUI backend), `gateway/` (messaging gateway, 25+ platform plugins), `acp_adapter/` (ACP editors), `web/`, `ui-tui/`, `apps/` (desktop, docs site).
- **Providers:** `providers/base.py` declares `ProviderProfile` (declarative: auth, endpoints, quirks). Client construction and credential rotation stay in `AIAgent`. Model-provider plugins in `plugins/model-providers/`.
- **Plugins:** `plugins/` includes memory, context_engine, delegation, browser, computer_use, cron_providers, config_backends, dashboard_auth, image_gen, video_gen, web, kanban, platforms, security-guidance, disk-cleanup, and more. Loader: `plugins/plugin_loader.py`.
- **Storage:** `persistence/`, `persistence_assembly.py`, `nyvora.state.py` (now only a deprecated compat shim; session storage moved behind the storage interface).
- **Tools:** `tools/` (large, ~hundreds of modules), `toolsets.py`, `model_tools.py`.
- **Skills:** `skills/` and `optional-skills/`.
- **Scheduling:** `cron/`, `plugins/cron_providers`.
- **Delegation:** `plugins/delegation`, `agent/delegation_*.py`, `tools/` (subagent). Upstream says delegation is a plugin type.
- **Security:** `approval/`, `gateway/authz_mixin.py`, `agent/ssl_verify.py`, `nyvora.dir_acl.py`, `plugins/security-guidance`.
- **Tests:** 9,325 `test_*.py` files under `tests/`. Canonical runner `scripts/run_tests.sh` (per-file isolation, TZ=UTC, PYTHONHASHSEED=0).
- **Dev guide:** `AGENTS.md` (root hub) + per-area AGENTS.md; long-form in `apps/docs/content/en/developer-guide/`.

Layer diagram (NYVORA target, not built yet):
```
NYVORA product layer (.nyvora/, future nyvora/ package)  ← Phase 1+
        │ uses only documented extension points
NYVORA upstream core (agent/, tools/, gateway/, plugins/, skills/)
```
Commit basis: upstream `750c82d8` (v1.0.2).
