# NYVORA troubleshooting

> Canonical FAQ: [`apps/docs/content/en/reference/faq.md`](../apps/docs/content/en/reference/faq.md).

First steps:

```bash
nyvora doctor            # static setup diagnosis
nyvora doctor --fix      # attempt automatic fixes (review output first)
tail -f ~/.nyvora/logs/gateway.log
```

| Symptom | Likely cause / first check |
| --- | --- |
| `nyvora: command not found` | Activation not sourced in this shell: `source ./activate` (or `.\activate.ps1`), then retry. |
| Provider/auth errors | `nyvora model` to re-pick the provider; confirm the matching key exists in `~/.nyvora/.env`. |
| Gateway silent | `nyvora gateway status`; check platform tokens in `~/.nyvora/.env` and `~/.nyvora/logs/gateway.log`. |
| Windows antivirus flags `uv.exe` | Known false positive on unsigned Rust binaries. Verify via Astral's attestation flow and whitelist the NYVORA `bin` **folder**, not the file hash. |
| Docs page blank in dashboard | The docs iframe needs an operator-configured base (`VITE_NYVORA_DOCS_BASE_URL` at web build time); the bundled docs in this repo always work offline. |
