# Memory Architecture (design target — not implemented)

Upstream NYVORA has a memory plugin (`plugins/memory/`, `memory_search`/`memory_get` tools, memory provider plugin doc in `apps/docs/.../memory-provider-plugin.md`). NYVORA must extend it, not duplicate it. Verification of exact upstream capabilities is pending in Phase 1.

Memory types (from the Directive): identity, semantic, episodic, temporal, operational, relationship.

Every memory record must carry: source, created_at, last_confirmed_at, confidence, sensitivity class, review/expiry policy, user-correction history, deletion/retention rule.

Rules: never promote an assumption to a confirmed fact; avoid indiscriminate storage; user can view, correct, export, and delete any memory.
Decision pending: ADR-0002.
