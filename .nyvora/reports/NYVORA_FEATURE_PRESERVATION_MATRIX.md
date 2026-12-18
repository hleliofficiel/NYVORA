# NYVORA Feature Preservation Matrix (2026-12-12, HEAD 91564536)

Every capability below is **retained in source** (nothing deleted).
Status reflects executed evidence, not aspiration. "Independence"
means NYVORA-owned implementation serving product boots — only
migrated-core rows qualify, and only partially (see P0 note).

| Capability | Location | Status | NYVORA migration | Compat | Missing / risk |
|---|---|---|---|---|---|
| CLI (nyvora/nyvora commands, subcommands) | nyvora.cli/main.py + 988 py | ⚠️ BROKEN by P0 (--help crash); --version OK | Identity/branding native; logic upstream | nyvora launcher sets NYVORA_LAUNCHED | P0 stdlib shadowing; full rewire to nyvora-owned CLI pending |
| Bootstrap/init order | nyvora.bootstrap.py / core/bootstrap.py | ✅ stdlib core native + standalone-proven | YES (core) | PM/compat/update bridges lazy | Boot still via nyvora.cli.main in product |
| Data home & profiles | core/home.py (+ nyvora.constants shim) | ✅ proven isolation | YES | same objects; scalar bridge | nyvora.cli still first importer in boot order |
| Runtime scope (multi-tenancy) | core/scope.py | ✅ proven | YES | same ContextVar | agent.runtime_scope binding layer upstream |
| Dir ACL / permissions | core/dir_acl.py | ✅ proven | YES | _granted sync bridge | Windows paths untested here (skipped) |
| Platform/node/subprocess env, scratch | core/platform.py, runtime_env.py | ⚠️ platform.py = P0 vector | YES | rebinds | Rename off stdlib name required |
| Security policy (secure dirs, private store) | core/security.py | ✅ slices green | YES | rebinds | — |
| Reasoning effort/routing config | core/reasoning.py | ✅ slices green | YES | rebinds | providers themselves upstream |
| Time/zones/DST | core/time.py | ✅ proven (DST/frozen) | YES (name shadows stdlib time — latent risk) | frozen-clock seam | Rename recommended with P0 fix |
| YAML config I/O | core/yaml_io.py | ✅ proven + security suites | YES | factory seam | ruamel version sensitivity (inherited) |
| Logging + redaction sink | core/logging_setup.py | ✅ proven; redacted sink | YES (setup) | scalar bridge + 3 seams | **Redaction engine (agent.redact) still upstream** — setup native, depth upstream |
| Sessions/state facade | core/state.py | ✅ proven safety | YES (facade) | reaper seams | Persistence Identity CLOSED 2026-12-13 (frozen `_persistence_identity.py`, single-object dual spelling); storage-engine risk retired — see Persistence engine row |
| Agent loop / conversation | agent/ (532 py) | preserved, unexercised e2e here | NO | — | Largest single lift; needs CLI boot (P0) first |
| Tools (277 py) + toolsets | tools/ | preserved | NO | — | Depends on agent + terminal_backends |
| Skills | skills/ (308) + optional-skills/ (820) | preserved | NO (content upstream) | home resolution native | Loading logic upstream |
| Plugins (301 py) + catalog | plugins/, plugin-catalog/ (2,975 files) | preserved | NO | — | Plugin API surface upstream |
| Model providers | plugins/model-providers/ (~30: anthropic, openai-compat, nous, bedrock, ollama…) + providers/ | preserved | NO | reasoning-effort config native | Provider profiles/routing upstream |
| Gateway (444 py) + bots/platforms | gateway/, bots/ | preserved | NO | logging/state bridges native | Long-lived process; shutdown/flush via native queue (proven unit-level) |
| Cron/automation | cron/ (69 py) | preserved; timezone-dependent parts native | NO | — | Scheduler upstream |
| TUI / desktop / web apps | ui-tui/ (684), apps/{desktop,docs,bootstrap-installer,shared} (7,629 files), web/ (297) | preserved | NO | — | Branding surfaces upstream (Phase-0 report lists them) |
| ACP adapter | acp_adapter/ (22 py) | preserved | NO | — | Entry points still nyvora-acp |
| Speech / browser / approval / terminal backends | speech/ approval/ browser/ terminal_backends/ | preserved | NO | terminal_scope peek in core | — |
| Persistence engine (SQLite WAL, repair, quarantine) | persistence/ (182 py) + persistence_assembly.py → native `src/nyvora/persistence` | ✅ behavior proven via facade tests; Identity CLOSED 2026-12-13 | YES (native `src/nyvora/persistence` + identity mechanism) | compat dual-spelling single object (`persistence.*` ≡ `nyvora.persistence.*`, legacy shims) | Frozen file: `_persistence_identity.py` edit only on proven defect; regression items T1–T3 DONE 2026-12-13 by env fix only (`pytest-asyncio==1.4.0` installed into `.venv` via `uv pip`, import verified 1.4.0 — sole cause of all 30 async failures; zero code/test/config changes, no test weakening; final 11-file regression 143 passed / 0 failed / 2 errors, name-diff FIXED 37/37, NEW 0, PERSISTENT 0); T4 baseline 2E identities unrecoverable (documented limitation, remains) |
| PM activation (environments, repair gates) | pm/ (60 py) | preserved | NO | bootstrap bridge | Gate still nyvora.cli-owned in product boots |
| utils (10 py, 479 importers) | utils/ → native `src/nyvora/utils` | ✅ behavior proven; baseline 804P/13S/0F reproduced post-move (2026-12-13) | YES (native `src/nyvora/utils` + `_utils_identity` finder, legacy-canonical) | compat dual-spelling single object (`utils.*` ≡ `nyvora.utils.*`, legacy shims; patch strings stable) | machine_name pre-step: cached fn in `nyvora.core.platform_detect` mirrors facts.py; url_safety pkg-import fixed to direct `utils.env` |
| Tests | tests/ (10,017 files) | preserved; direct-pytest slices used | parity tests added per unit | — | Canonical pm runner times out here (known) |
| Docs | docs/ (public) + .nyvora/ (private) | preserved | NYVORA docs in .nyvora; README rebranded (Phase 0) | — | apps/docs branding upstream |

## Reading guide
- "YES (core)" = real NYVORA implementation exists and is tested;
  product boots may still reach it through the shim.
- Nothing in this matrix claims a capability is *independent*
  unless its whole execution path is NYVORA-owned — today that is
  true only for library-level probes (standalone core proofs).
- The P0 shadowing defect (§3 of the audit) currently breaks the
  top row (CLI), which transitively blocks honest e2e claims for
  agent/tools/gateway rows until fixed.
