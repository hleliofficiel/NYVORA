# Execution Architecture (design target)

Task contract fields: objective, expected outcome, constraints, permissions, plan, dependencies, verification method, recovery strategy, final status.
States: Planned, Awaiting approval, Running, Blocked, Verification pending, Completed, Failed, Cancelled, Partially completed.
Rule: an attempted action is never reported as a successful outcome without evidence.
Upstream reference points: `approval/`, `cron/`, `agent/conversation_loop.py`, sandbox/terminal backends in `terminal_backends/`.
Ledger: not implemented; design in ADR-0004 (Phase 2).
