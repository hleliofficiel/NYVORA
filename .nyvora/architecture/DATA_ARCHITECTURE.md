# Data Architecture

Status: Phase 0 audit only. No NYVORA data model exists yet.

- NYVORA session/state storage is behind `persistence/` and `persistence_assembly.py` (see `nyvora.state.py` deprecation note).
- Config: `cli-config.yaml.example`, `.env.example`; `nyvora.yaml_io.py`; config loader in `gateway/config_loader.py`.
- Rule: user config and data (`NYVORA_HOME`) must never be overwritten by NYVORA installs. Use a separate `NYVORA_HOME` when NYVORA-specific data appears (ADR-0001 follow-up).
- Migrations: required for any DB change (engineering standard). Use upstream's migration approach; decide in ADR-0002.
