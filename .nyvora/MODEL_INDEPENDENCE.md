# Model Independence

Principle: no persistent knowledge may live inside a model, provider, or chat session.

Current state (Phase 0): NYVORA already has a provider-profile layer (`providers/base.py`, `ProviderProfile`, declarative; client construction stays in `AIAgent`) and a model-provider plugin type (`plugins/model-providers/`). NYVORA has NOT added anything here yet.

Phase 1 target (not built): provider abstraction (OpenAI, Anthropic, Google, open-source, local, custom OpenAI-compatible), capability registry, standardized message/tool interfaces, retry/fallback, health checks, token/cost tracking, model router. A model switch must never erase memories, identity, projects, tasks, skills, agent configs, execution history, decisions.

Continuity artifacts that must survive any model change: `.nyvora/**`, `NYVORA_RESUME.md`, git history, NYVORA state/memory stores.
