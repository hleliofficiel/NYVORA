# NYVORA configuration

> Canonical reference: [`apps/docs/content/en/user-guide/configuration.mdx`](../apps/docs/content/en/user-guide/configuration.mdx)
> and [`environment-variables.md`](../apps/docs/content/en/reference/environment-variables.md).

| What | Where |
| --- | --- |
| Model provider + default model | `nyvora model`, stored in `~/.nyvora/config.yaml` (`model.provider`, `model.model`) |
| Secrets / API keys | `~/.nyvora/.env` (copy [`.env.example`](../.env.example); never commit `.env`) |
| Toolsets per platform | `nyvora tools` |
| Profiles (isolated agents) | `nyvora -p <name> …`, stored under `~/.nyvora/profiles/<name>/` |

Operator-configured service URLs (all empty/off by default — NYVORA ships no
hosted endpoints): `NYVORA_DOCS_BASE_URL`, `NYVORA_UPDATE_REPOSITORY`,
`NYVORA_CATALOG_BASE_URL`, `NYVORA_SKILLS_INDEX_URL`,
`NYVORA_PLUGIN_CATALOG_URL`, `NYVORA_DIAGNOSTICS_BASE_URL`,
`NYVORA_ARTIFACT_MIRROR_URL`, `NYVORA_DOCKER_IMAGE`.
