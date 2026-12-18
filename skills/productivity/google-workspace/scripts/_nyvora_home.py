"""Resolve NYVORA_HOME for standalone skill scripts.

Skill scripts may run outside the NYVORA process (e.g. system Python,
nix env, CI) where ``nyvora.constants`` is not importable.  This module
provides the same ``get_nyvora_home()`` and ``display_nyvora_home()``
contracts as ``nyvora.constants`` without requiring it on ``sys.path``.

When ``nyvora.constants`` IS available it is used directly so that any
future enhancements (profile resolution, Docker detection, etc.) are
picked up automatically.  The fallback path replicates the core logic
from ``nyvora.constants.py`` using only the stdlib.

All scripts under ``google-workspace/scripts/`` should import from here
instead of duplicating the ``NYVORA_HOME = Path(os.getenv(...))`` pattern.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from nyvora.constants import display_nyvora_home
    from nyvora.constants import get_nyvora_home
except (ModuleNotFoundError, ImportError):

    def get_nyvora_home() -> Path:
        """Return the NYVORA home directory (default: ~/.nyvora).

        Mirrors ``nyvora.constants.get_nyvora_home()``."""
        val = os.environ.get("NYVORA_HOME", "").strip()
        return Path(val) if val else Path.home() / ".nyvora"

    def display_nyvora_home() -> str:
        """Return a user-friendly ``~/``-shortened display string.

        Mirrors ``nyvora.constants.display_nyvora_home()``."""
        home = get_nyvora_home()
        try:
            return "~/" + home.relative_to(Path.home()).as_posix()
        except ValueError:
            return str(home)
