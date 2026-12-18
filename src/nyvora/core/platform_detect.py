"""NYVORA core platform helpers: managed Node discovery and host detection.

Moved from the foundation constants module under ADR-0003 (owner-approved
2026-12-12): primary implementation. `nyvora.constants` rebinds these
names to this module when `src/nyvora/` is present (compat shim);
isolated stages keep the local bodies. Stdlib-only at import time
(pm imports are lazy, as before).

See LICENSE for upstream foundation attribution.
"""

from __future__ import annotations

import functools
import os
import platform
import re
import shutil
import sys
from pathlib import Path

from nyvora.core.home import get_data_home as _get_data_home


@functools.cache
def machine_name() -> str:
    """Return the lowercased machine architecture reported by the OS.

    Mirrors ``nyvora.hostplatform/host/facts.py:53`` (native home for the
    utils.atomic_rename consumer; Step-3 pre-step).
    """
    return platform.machine().strip().lower()


def _call_get_data_home():
    compat = sys.modules.get("nyvora.constants")
    if compat is not None:
        fn = getattr(compat, "get_nyvora_home", None)
        if fn is not None:
            return fn()
    return _get_data_home()


_WINDOWS_NODE_SHIMS = {
    "npm": ["npm.cmd", "npm.exe", "npm"], "npx": ["npx.cmd", "npx.exe", "npx"], "node": ["node.exe", "node"],
}


def iter_node_dirs(home: Path | None = None) -> list[Path]:
    """Historical layout for old-updater diagnostics, never runtime selection."""
    node_dir = (home or _call_get_data_home()) / "node"
    return [node_dir, node_dir / "bin"] if sys.platform == "win32" else [node_dir / "bin", node_dir]


def _candidate_node_command_names(command: str) -> list[str]:
    base = Path(command).name
    if sys.platform != "win32" or "." in base:
        return [base]
    # Prefer npm.cmd: PowerShell may block npm.ps1 by policy; CreateProcess cannot launch a bare .ps1.
    return _WINDOWS_NODE_SHIMS.get(base.lower(), [f"{base}.cmd", f"{base}.exe", base])


def _run_version_probe(argv: list[str], **kwargs):
    """Run a hidden ``--version`` probe; ``None`` when it cannot run."""
    import subprocess
    try:
        from nyvora.cli._subprocess_compat import windows_hide_flags
        return subprocess.run(  # noqa: PLW1510 -- forwarding wrapper: callers pass subprocess kwargs via **kwargs (check may arrive through it); an explicit check=False would raise TypeError
            argv, capture_output=True, timeout=10, creationflags=windows_hide_flags(), **kwargs,
        
        )
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def _version_probe_ok(path: str) -> bool:
    """True when ``<path> --version`` exits 0 under the NYVORA-managed Node PATH."""
    result = _run_version_probe([path, "--version"], env=with_node_path())
    return result is not None and result.returncode == 0


# Install tree root (this file lives at <install_root>/nyvora.constants.py). Used by secure_parent_dir() to
# skip chmod on the install dir — chmodding it 0700 breaks nyvora-user traversal in Docker (UID 10000). See
# #25821, #93050.


def _is_executable_file(path: str) -> bool:
    """``exists()`` follows symlinks, so a dangling link never spawns a probe."""
    return os.path.exists(path) and os.access(path, os.X_OK)


def node_tool_runnable(path: str | None) -> bool:
    """True only when *path* is a Node/npm/npx binary that actually runs (``--version`` probe)."""
    if not path:
        return False
    present = Path(path).is_file() if sys.platform == "win32" else _is_executable_file(path)
    return present and _version_probe_ok(path)


def managed_node_tree_present(home: Path | None = None) -> bool:
    """Read-only legacy artifact detection for already-running old updaters."""
    names = [n for c in ("node", "npm", "npx") for n in _candidate_node_command_names(c)]
    return any((directory / name).is_file() for directory in iter_node_dirs(home) for name in names)


def find_node_executable(command: str) -> str | None:
    """Read PM's selected Node/npm/npx; ``None`` when PM has not installed it.

    Never falls back to the user's PATH copy (callers ``pm.ensure`` on ``None``):
    mixing toolchains breaks native-addon ABIs and npm caches. Explicit
    executable paths remain caller-owned. Discovery never installs, probes,
    repairs, or activates the retired ``NYVORA_HOME/node`` layout.
    """
    command = str(command)
    if any(sep in command for sep in ("/", "\\")):
        if sys.platform == "win32":
            return command if Path(command).is_file() else None
        return shutil.which(command)
    base = command.lower()
    for suffix in (".cmd", ".exe", ".ps1"):
        base = base.removesuffix(suffix)
    package_name = {"node": "node", "npm": "npm", "npx": "npm"}.get(base)
    if package_name is not None:
        from pm import installed_package

        installed = installed_package(package_name)
        if installed is None or installed.binary is None:
            return None
        if base != "npx":
            return str(installed.binary)
        for name in _candidate_node_command_names("npx"):
            candidate = installed.binary.parent / name
            if candidate.is_file():
                return str(candidate)
        return None
    if sys.platform != "win32":
        return shutil.which(command)
    directories = [d for d in os.environ.get("PATH", "").split(os.pathsep) if d]
    for name in _candidate_node_command_names(command):
        for directory in directories:
            candidate = Path(directory) / name
            if candidate.is_file():
                return str(candidate)
    return None


def with_node_path(env: dict[str, str] | None = None) -> dict[str, str]:
    """Compose installed PM npm and its Node dependency without provisioning."""
    from pm import env_for

    return env_for("npm", base_env=env)


def is_termux() -> bool:
    """Delegate Termux detection without making the bootstrap constants module depend on the full package."""
    from nyvora.hostplatform.host.runtime import is_termux as detect

    return detect()


def is_wsl() -> bool:
    """Delegate WSL detection without making the bootstrap constants module depend on the full package."""
    from nyvora.hostplatform.host.runtime import is_wsl as detect

    return detect()


def is_container() -> bool:
    """Delegate container detection without making the bootstrap constants module depend on the full package."""
    from nyvora.hostplatform.host.runtime import is_container as detect

    return detect()


def _detect_container() -> bool:
    """Keep the historical test seam while delegating canonical detection."""
    from nyvora.hostplatform.host.runtime import _detect_container as detect

    return detect()


def windows_path_to_wsl(path: str) -> str | None:
    """Convert a Windows drive path (``C:\\...``) to its ``/mnt/<drive>/...`` form."""
    match = re.match(r"^([A-Za-z]):[\\/](.*)$", str(path or "").strip())
    return f"/mnt/{match.group(1).lower()}/{match.group(2).replace(chr(92), '/')}" if match else None


def wsl_unc_path_to_posix(path: str) -> str | None:
    """Convert a ``\\\\wsl.localhost\\<distro>\\...`` (or legacy ``\\\\wsl$``) UNC path to POSIX."""
    normalized = str(path or "").strip().replace("/", "\\")
    match = re.match(r"^\\\\wsl(?:\.localhost|\$)\\[^\\]+\\(.*)$", normalized, re.IGNORECASE)
    return "/" + match.group(1).replace("\\", "/") if match else None




def _call_is_wsl() -> bool:
    compat = sys.modules.get("nyvora.constants")
    if compat is not None:
        fn = getattr(compat, "is_wsl", None)
        if fn is not None and fn is not is_wsl:
            return bool(fn())
    return is_wsl()

def translate_cwd_for_wsl_backend(cwd: str) -> str:
    """Map a Windows-host cwd (drive path or ``\\\\wsl.localhost\\`` UNC) to POSIX when NYVORA runs in WSL.

    No-op off WSL and for paths already POSIX.
    """
    if not _call_is_wsl():
        return cwd
    for translator in (wsl_unc_path_to_posix, windows_path_to_wsl):
        translated = translator(cwd)
        if translated is not None:
            return translated
    return cwd
