"""Resolve NYVORA_HOME for standalone skill scripts.

Skill scripts may run outside the NYVORA process (system Python, nix env,
CI) where ``nyvora.constants`` is not importable.  This module provides the
same ``get_nyvora_home()`` contract without requiring it on ``sys.path``.

When ``nyvora.constants`` IS available it is used directly so profile
resolution and any future enhancements are picked up automatically.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from nyvora.constants import get_nyvora_home
except (ModuleNotFoundError, ImportError):

    def get_nyvora_home() -> Path:
        """Return the NYVORA home directory (default: ``~/.nyvora``)."""
        val = os.environ.get("NYVORA_HOME", "").strip()
        return Path(val) if val else Path.home() / ".nyvora"
