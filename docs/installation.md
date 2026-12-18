# NYVORA installation

> Short entry point. The canonical, continuously maintained guide is
> [`apps/docs/content/en/getting-started/installation.md`](../apps/docs/content/en/getting-started/installation.md)
> (platform matrix: [`platform-support.md`](../apps/docs/content/en/getting-started/platform-support.md)).

NYVORA ships **no hosted installer download** and no official remote repository.
Install from a trusted local checkout:

| Platform | Command (from the checkout) |
| --- | --- |
| Linux / macOS / WSL2 | `source ./activate` |
| Windows (PowerShell) | `.\activate.ps1` |
| Headless / unattended | `scripts/install.sh` or `scripts/install.ps1` from inside the checkout; set `NYVORA_REPO_URL` to your own fork/mirror for clone-based installs |

Requirements: Python 3.11–3.14 (PM provisions a pinned 3.14), Git, and network
access for the pinned dependencies your chosen features need. If a prerequisite
is missing, activation/install stops with a named, actionable error — there is
no silent fallback to a hosted service.

After activation:

```bash
nyvora setup     # configure provider/model/tools/gateway
nyvora doctor    # verify the setup
nyvora           # first conversation
```
