# Agent Architecture

- Primary/orchestrator: the main `AIAgent` session (NYVORA "Chief Orchestrator").
- Delegation: use upstream delegation (`plugins/delegation`, `agent/delegation_*.py`). Do not reinvent.
- Specialist roles are defined in `.nyvora/agents/AGENT_ROLES.md` (logical roles, not always-on processes).
- Concurrency rule: no two agents edit the same files; use separate git branches or worktrees.
