# Model Switch Protocol

1. Before switching, save progress into `.nyvora/` (state, next actions, handoff).
2. The new model must start from `NYVORA_RESUME.md`, not from chat memory.
3. Verify claims against the repo, git state, and tests — never trust a prior agent's written claim alone.
4. A switch never erases memories, projects, skills, configs, history, or decisions.
