"""NYVORA core directory-security policy: owner-only modes, managed/container rules, ownership.

Moved from the foundation constants module under ADR-0003 (owner-approved
2026-12-12): primary implementation. `nyvora.constants` rebinds these
names when `src/nyvora/` is present (compat shim); isolated stages keep
the local bodies. Stdlib-only at import time.

See LICENSE for upstream foundation attribution.
"""

from __future__ import annotations

import contextlib
import os
import stat
import sys
from pathlib import Path

from nyvora.core.platform_detect import _detect_container, is_container


def _call_get_managed_system(home=None):
    compat = sys.modules.get("nyvora.constants")
    if compat is not None:
        fn = getattr(compat, "get_managed_system", None)
        if fn is not None:
            return fn(home)
    from nyvora.core.runtime_env import get_managed_system

    return get_managed_system(home)


def _call_container_or_chmod_skipped():
    compat = sys.modules.get("nyvora.constants")
    if compat is not None:
        fn = getattr(compat, "_container_or_chmod_skipped", None)
        if fn is not None and fn is not _container_or_chmod_skipped:
            return bool(fn())
    return _container_or_chmod_skipped()


def _call_detect_container():
    compat = sys.modules.get("nyvora.constants")
    if compat is not None:
        fn = getattr(compat, "_detect_container", None)
        if fn is not None and fn is not _detect_container:
            return bool(fn())
    return _detect_container()

def _container_or_chmod_skipped() -> bool:
    """Container/chmod-skip detection: the ``NYVORA_CONTAINER``/``NYVORA_SKIP_CHMOD`` operator
    overrides on top of the canonical :func:`_detect_container` signals (same breadth as
    :func:`is_container` — Docker/Podman/LXC/Kubernetes, cgroup and root-mountinfo). The cached
    :func:`is_container` itself is deliberately avoided: it ignores these env overrides and is
    computed only once per process, so tests could not flip it. Volume-mounted config is not
    forced to owner-only in containers: gateway and dashboard may run as different UIDs, or
    the mount itself needs broader permissions."""
    if os.environ.get("NYVORA_CONTAINER") or os.environ.get("NYVORA_SKIP_CHMOD"):
        return True
    return _call_detect_container()


def _resolve_nyvora_uid_gid() -> tuple[int | None, int | None]:
    """Read NYVORA_UID / NYVORA_GID (set by Docker deployments); (None, None) if unset/invalid/Windows.
    The entrypoint chowns NYVORA_HOME once, but subdirs created at runtime (``profiles/<name>/``)
    need the same chown or they land root:root and block later uid-mapped workers.

    Docker containers running NYVORA commonly set these to map the in-container user to a host user so
    volume-mounted state files end up with the right ownership. See #34107.
    """
    if sys.platform == "win32":
        return None, None

    def _env_int(name: str) -> int | None:
        try:
            return int(os.environ.get(name, "").strip() or None)
        except (TypeError, ValueError):
            return None

    return _env_int("NYVORA_UID"), _env_int("NYVORA_GID")


def _chown_to_nyvora_uid(path) -> None:
    """Chown ``path`` to ``NYVORA_UID:NYVORA_GID`` when set; EPERM/ENOENT are non-fatal (the
    entrypoint's startup chown -R fixes ownership on the next restart).

    Used by :func:`apply_secure_dir_policy` to keep ownership consistent across all directories
    created by ``ensure_nyvora_home`` on Docker deployments. See #34107.
    """
    uid, gid = _resolve_nyvora_uid_gid()
    if uid is None and gid is None:
        return
    try:
        os.chown(path, uid if uid is not None else -1, gid if gid is not None else -1)
    except (OSError, AttributeError, NotImplementedError):
        pass


def apply_secure_dir_policy(path, *, home: str | Path | None = None) -> None:
    """Apply the canonical NYVORA home-directory permission policy to *path*.

    Owner-only ``0700`` by default, but the operator's explicit and managed sharing choices
    win (#117347): managed installs are left exactly as the package manager / activation
    script set them (#77579); in a container only an explicit ``NYVORA_HOME_MODE`` is applied
    (a bind-mounted data dir is often shared with sibling containers, #10757); elsewhere
    ``NYVORA_HOME_MODE`` (e.g. ``0701``, ``2770``) is passed to the host's ``chmod``. Special
    bits may be cleared by the host filesystem (macOS commonly clears setgid on directories
    whose group the caller does not belong to). ``NYVORA_UID`` / ``NYVORA_GID`` ownership is
    applied when those env vars are set (#34107).

    ``home`` (keyword-only: both arguments are path-likes) names the home whose managed-mode
    marker is read, for callers that already resolved it; without it the effective home is
    consulted.

    Import-safe twin of ``nyvora.cli.config._secure_dir`` (which delegates here), so callers
    outside the CLI package — like :func:`get_scratch_dir` — share one policy implementation.
    """
    if _call_get_managed_system(home) is not None:
        return
    explicit_mode = os.environ.get("NYVORA_HOME_MODE", "").strip()
    # Cron checks these directories every cycle. When the requested mode already matches and
    # no ownership override applies, skip both container detection and the redundant chmod.
    if not explicit_mode and _resolve_nyvora_uid_gid() == (None, None):
        try:
            if stat.S_IMODE(os.stat(path).st_mode) == 0o700:
                return
        except OSError:
            pass
    if _call_container_or_chmod_skipped() and not explicit_mode:
        _chown_to_nyvora_uid(path)
        return
    try:
        mode = int(explicit_mode or "700", 8)
    except ValueError:
        mode = 0o700
    try:
        os.chmod(path, mode)
    except (OSError, NotImplementedError):
        pass
    _chown_to_nyvora_uid(path)


def ensure_private_store(path: str | Path, *, home: str | Path | None = None) -> int:
    """Create *path* (parents too) as an owner-only ``0700`` credential store and return the
    ``subprocess`` ``umask`` for a child that writes secrets into it: ``0o077``, so files the child
    creates land ``0600`` (a child's own ``writeFile`` takes the process umask, which this caller
    cannot otherwise reach). An existing store is tightened too: files written before this policy
    keep their mode, so the directory is what closes them off.

    Managed installs (group-share by design, #77579) and containers / ``NYVORA_SKIP_CHMOD``
    (mounts shared across UIDs) keep the inherited modes and get ``-1`` (inherit the umask): the
    carve-outs ``nyvora.cli.config._secure_file`` makes. ``NYVORA_HOME_MODE`` is not applied: it
    opens the home for traversal to a served subdirectory, never to a credential store.
    """
    from nyvora.dir_acl import make_user_dir

    private = _call_get_managed_system(home) is None and not _call_container_or_chmod_skipped()
    target = make_user_dir(path, mode=0o700 if private else 0o777, parents=True, exist_ok=True)
    if not private:
        return -1
    with contextlib.suppress(OSError, NotImplementedError):
        os.chmod(target, 0o700)
    return 0o077
