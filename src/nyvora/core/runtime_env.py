"""NYVORA core runtime environment: subprocess home, scratch space, launch-env guards.

Moved from the foundation constants module under ADR-0003 (owner-approved
2026-12-12): primary implementation. `nyvora.constants` rebinds these
names when `src/nyvora/` is present (compat shim); isolated stages keep
the local bodies. Stdlib-only at import time.

See LICENSE for upstream foundation attribution.
"""

from __future__ import annotations

import contextlib
import os
import sys
from collections.abc import MutableMapping
from pathlib import Path

from nyvora.core.home import (
    _env_get,
    _expand_home,
    _is_profile_home,
    _norm_home_path,
    _profile_home_path,
    get_data_home,
    get_process_home,
    get_real_home,
)
from nyvora.core.platform_detect import is_container
from nyvora.core.security import apply_secure_dir_policy


def _call_get_data_home():
    compat = sys.modules.get("nyvora.constants")
    if compat is not None:
        fn = getattr(compat, "get_nyvora_home", None)
        if fn is not None:
            return fn()
    return get_data_home()


def _call_is_container():
    compat = sys.modules.get("nyvora.constants")
    if compat is not None:
        fn = getattr(compat, "is_container", None)
        if fn is not None and fn is not is_container:
            return bool(fn())
    return is_container()


def _call_apply_scratch_tmp_env(env):
    compat = sys.modules.get("nyvora.constants")
    if compat is not None:
        fn = getattr(compat, "apply_scratch_tmp_env", None)
        if fn is not None and fn is not apply_scratch_tmp_env:
            return fn(env)
    return apply_scratch_tmp_env(env)


_HOME_MODE_ALIASES = {"isolated": "profile", "profile_home": "profile", "profile-home": "profile",
                      "host": "real", "user": "real", "real_home": "real", "real-home": "real"}


SCRATCH_TMP_ENV_VARS = ("TMPDIR", "TMP", "TEMP")


SCRATCH_DIR_MARKER_ENV = "NYVORA_SCRATCH_DIR"


SCRATCH_MAX_IDLE_HOURS = 24


_SCRATCH_PRUNE_STAMP = ".last_prune"


_SCRATCH_PRUNE_INTERVAL_SECONDS = 3600


_scratch_pruned_roots: set[Path] = set()


SOCKET_TMPDIR_MAX_LEN = 50


GATEWAY_FATAL_CONFIG_EXIT_CODE = 78


LAUNCH_ONLY_ENV_KEYS = frozenset({"NYVORA_MANAGED_DIR", "NYVORA_HOME", "GATEWAY_STATUS_REPORT_URL",
                                  "NYVORA_INSTALL_STATE_DIR", "NYVORA_POOL_CLAIM_SECRET"})


_MANAGED_TRUE_VALUES = ("true", "1", "yes")


_LEGACY_MANAGED_SYSTEM = "nixos"


_IGNORED_MANAGED_VALUES = frozenset({"brew", "homebrew"})


_MANAGED_FALSE_VALUES = frozenset({"false", "0", "no", "off"})


def _bound_terminal_home_mode() -> str | None:
    """The bound profile's ``TERMINAL_HOME_MODE``, or ``None`` with no terminal scope bound or a policy
    without the key: a session policy frozen before ``home_mode`` was projected keeps the process value
    it ran with, not ``auto``. A served profile's turn must not read the LAUNCH profile's bridged value
    from ``os.environ`` (#146103). Read through ``sys.modules`` for the same boot-path reason as
    ``get_nyvora_home_override``: no scope can be bound before ``terminal_backends.terminal_scope`` is imported."""
    get_terminal_scope = getattr(sys.modules.get("terminal_backends.terminal_scope"), "get_terminal_scope", None)
    policy = get_terminal_scope() if get_terminal_scope is not None else None
    mode = None if policy is None else policy.get("TERMINAL_HOME_MODE")
    return None if mode is None else str(mode).strip() or "auto"


def get_subprocess_home(env: dict[str, str] | None = None) -> str | None:
    """Subprocess ``HOME`` override, or ``None``.

    ``auto``: hosts keep real HOME (repairing a profile-home parent), containers use
    ``{NYVORA_HOME}/home``; ``real``: always real HOME; ``profile``: always the profile home.
    """
    env = env or {}
    profile_home = _profile_home_path(env)
    mode = (_bound_terminal_home_mode() or _env_get(env, "TERMINAL_HOME_MODE", "auto")).lower() or "auto"
    mode = _HOME_MODE_ALIASES.get(mode, mode)

    if mode == "profile":
        return profile_home
    real_home = get_real_home(env)
    current_home = _env_get(env, "HOME")
    repaired = real_home if _norm_home_path(real_home) != _norm_home_path(current_home) else None
    if mode == "real":
        return repaired

    if profile_home and _call_is_container():
        return profile_home
    if not current_home or _is_profile_home(current_home, profile_home):
        return repaired
    return None


def apply_subprocess_home_env(env: MutableMapping[str, str]) -> None:
    """Apply NYVORA' subprocess HOME contract to *env* in-place: ``HOME``/``NYVORA_REAL_HOME``
    per the home mode, and the temp vars re-pointed at ``env["NYVORA_HOME"]``'s scratch dir."""
    real_home = get_real_home(env)
    if real_home:
        env["NYVORA_REAL_HOME"] = real_home
    home = get_subprocess_home(env)
    if home:
        env["HOME"] = home
    _call_apply_scratch_tmp_env(env)


# --- Scratch dir: NYVORA' own temp space, never the system /tmp ---
# System temp is tmpfs on most Linux distros and containers, so browser profiles, PTY probes,
# download spools and every ``tempfile.mkdtemp()`` a NYVORA-launched script performs eat RAM
# and vanish on reboot. ``NYVORA_HOME/cache/scratch`` is real storage with an IDLE retention:
# an entry lives while anything inside it is still being written and goes 24h after the last
# write anywhere in its subtree. A fixed age was wrong both ways — a directory's own mtime only
# moves when a direct child is added or removed, so a lane writing deep inside a tree looked
# untouched and lost its worktree at the deadline, while finished trees (a 7 GB clone with its
# own venv per campaign lane) sat for three days and filled the disk.


def socket_safe_tmpdir() -> str:
    """Temp root short enough for AF_UNIX sockets. The scratch dir usually fits; macOS
    ``TMPDIR`` never does and a deep profile home may not, so those fall back to the OS
    default root for sockets only (everything else stays in the scratch dir)."""
    import tempfile
    if sys.platform == "darwin":
        return "/tmp"  # no-tmp: ok — AF_UNIX 104-byte socket path limit on darwin
    candidate = tempfile.gettempdir()
    if len(candidate) <= SOCKET_TMPDIR_MAX_LEN or not os.path.isdir("/tmp"):  # no-tmp: ok — probe, not a write target
        return candidate
    return "/tmp"  # no-tmp: ok — AF_UNIX 108-byte socket path limit on Linux


# ---- Launch-only env vars ----
# Only the real launch environment (service unit ``Environment=``, container image, operator
# export) may set these. Every NYVORA user-writable layer skips them, so a user ``.env`` or a
# user-configured secret source cannot repoint a deployment bootstrap value. ``NYVORA_MANAGED_DIR``
# would void administrator policy at a directory the user controls (#135200); ``NYVORA_HOME``
# moves identity, policy and plugin scope wholesale — one write to ``~/.nyvora/.env`` would
# otherwise relocate SOUL.md, config.yaml, plugins, skills and cron on the next start (#144685).
# ``GATEWAY_STATUS_REPORT_URL`` turns on gateway status reports to a URL the hosting deployment
# chose (``gateway/status_report``): the launch stamp is its opt-in, so no user-writable layer may
# turn reports on or point them somewhere else. ``NYVORA_INSTALL_STATE_DIR`` names the folder a
# launcher gave its process for install state (``pm.environments.named_install_state_dir``): a value
# read from a file after start-up would move every later lock and marker somewhere else.
# Skipped by ``nyvora.cli.env_loader._load_dotenv_with_fallback``,
# ``nyvora.cli.config.reload_env``, ``agent.secret_sources.registry.apply_all`` (reported as
# ``skipped_protected``) and ``onepassword.apply_onepassword_secrets``; refused by the ``.env``
# writers (``validate_env_var_name_for_write``) and never mirrored by ``_publish_env_value``.


def is_launch_only_env_key(name: str) -> bool:
    """True when ``name`` is a launch-only key in any letter case. Windows env names are
    case-insensitive, so ``nyvora_managed_dir=`` in a ``.env`` would set ``NYVORA_MANAGED_DIR``;
    folding on POSIX too is harmless (a lowercase name there is a distinct var nothing reads)."""
    return name.upper() in LAUNCH_ONLY_ENV_KEYS


# ---- Managed mode (NixOS declarative config) ----
# Canonical home of "is this install package-manager managed": ``nyvora.cli.config`` re-exports
# these, and :func:`apply_secure_dir_policy` below reads them. Lives here because constants
# must stay import-safe from the CLI.


def get_managed_system(home: str | Path | None = None) -> str | None:
    """Return the package manager owning this install, if any.
    Signals: NYVORA_MANAGED env var (systemd service) or a ``.managed`` marker file in
    NYVORA_HOME (NixOS activation script — interactive shells don't see the service env).
    An unreadable or empty marker still counts as managed (the legacy NixOS shape).

    ``home`` names the home whose marker file is read, for callers that already resolved it
    (:func:`get_scratch_dir` at boot, before ``--profile`` re-homes the process).
    Defaults to the effective home."""
    marker = os.getenv("NYVORA_MANAGED", "").strip().lower() or None
    managed_marker = (Path(home) if home is not None else _call_get_data_home()) / ".managed"
    if marker is None and managed_marker.exists():
        try:
            marker = managed_marker.read_text(encoding="utf-8", errors="replace").strip().lower()
        except OSError:
            marker = ""
    if marker is None or marker in _IGNORED_MANAGED_VALUES or marker in _MANAGED_FALSE_VALUES:
        return None
    if marker == "" or marker in _MANAGED_TRUE_VALUES:
        return _LEGACY_MANAGED_SYSTEM
    return marker


def get_scratch_dir(home: str | Path | None = None, *, prune: bool = True) -> Path:
    """``<home>/cache/scratch`` (created, owner-only); *home* defaults to the active NYVORA home.

    Every NYVORA process and child gets ``TMPDIR``/``TMP``/``TEMP`` pointed here at boot (see
    :func:`export_scratch_tmp_env`), so ``tempfile`` defaults land here without call sites
    knowing. Each scratch root's idle entries (idle for ``SCRATCH_MAX_IDLE_HOURS``) are pruned at
    most once per hour across processes (stamp file), and a process asks at most once per root
    it has handed a pass off for, so a fan-out of children stays cheap. A process that outlives
    the hour (the gateway) re-asks :func:`prune_scratch_dir_if_due` for every root it serves.
    The pass itself runs in a detached child process (``nyvora.constants_scratch_detach``): the
    directory is created and permissioned before this returns, no caller (the boot hook
    included) waits on the idle scan or the ``rmtree`` of a multi-GB entry, and the pass still
    finishes when the caller is a ``nyvora`` command that exits a moment later.

    Permissions follow :func:`apply_secure_dir_policy`, so an explicit ``NYVORA_HOME_MODE`` or
    a managed/shared home is honored instead of a blanket ``0700`` (#117347).
    """
    base = Path(home) if home is not None else _call_get_data_home()
    scratch = base / "cache" / "scratch"
    try:
        scratch.mkdir(parents=True, exist_ok=True)
        if sys.platform != "win32":
            # The caller's home decides the policy: re-reading the effective home here would
            # warn about a profile the CLI has not switched to yet (boot scratch setup).
            apply_secure_dir_policy(scratch, home=base)
    except OSError:
        pass
    if prune:
        _prune_scratch_dir_once(scratch)
    return scratch


def prune_scratch_dir(scratch: Path | None = None, max_idle_hours: float = SCRATCH_MAX_IDLE_HOURS) -> int:
    """Delete top-level scratch entries with no write anywhere in their subtree for
    *max_idle_hours*, reaping processes and git worktree registrations rooted in them
    first (``nyvora.constants_scratch``); return the count removed. Each removal, each
    kill and each entry rescued mid-prune is recorded in ``<home>/logs/scratch-prune.log``
    (*scratch* is ``<home>/cache/scratch``)."""
    from nyvora.constants_scratch import prune_idle_entries

    root = scratch if scratch is not None else get_scratch_dir(prune=False)
    log_file = root.parent.parent / "logs" / "scratch-prune.log"
    return prune_idle_entries(root, max_idle_hours, frozenset({_SCRATCH_PRUNE_STAMP}), log_file)


def prune_scratch_dir_if_due(scratch: Path, *, running_service: bool = False) -> bool:
    """Start the detached idle prune of *scratch* when its hourly stamp has lapsed; True when a
    pass was handed off.

    The one place that decides "is this root due, stamp it, start the pass". The boot hook and
    every :func:`get_scratch_dir` caller reach it through the once-per-root gate below; a process
    that outlives the hour (gateway housekeeping) calls it for each root it serves. The caller
    names the root: nothing here resolves a home, so it is safe on a thread that carries no
    profile scope. A stamp that cannot be read is due; one that cannot be written starts nothing.

    *running_service* says who collects the pass when it ends (``spawn_prune``): a caller that
    stays up as itself passes True and keeps the pass as its child; the default is a process that
    is still booting and may replace itself, whose pass is handed to init.
    """
    import time
    stamp = scratch / _SCRATCH_PRUNE_STAMP
    try:
        if time.time() - stamp.stat().st_mtime < _SCRATCH_PRUNE_INTERVAL_SECONDS:
            return False
    except OSError:
        pass
    started = False
    with contextlib.suppress(Exception):
        stamp.touch()
        from nyvora.constants_scratch_detach import spawn_prune

        spawn_prune(scratch, running_service=running_service)
        started = True
    return started


def _prune_scratch_dir_once(scratch: Path) -> None:
    # Per resolved root, never per process: a CLI that boots on the default home and then
    # re-homes to ``--profile``, or a gateway serving many homes, owes each root its own pass.
    # A root is recorded only once a pass was handed off, so a first call that lands inside
    # the stamped hour (a restart minutes after a prune) does not spend the root's chance.
    root = scratch.resolve()
    if root not in _scratch_pruned_roots and prune_scratch_dir_if_due(scratch):
        _scratch_pruned_roots.add(root)


def scratch_dir_usage_bytes(scratch: Path | None = None) -> int:
    """Total bytes under the scratch dir (for ``nyvora doctor``); 0 when unreadable."""
    root = scratch if scratch is not None else get_scratch_dir(prune=False)
    total = 0
    for dirpath, _dirnames, filenames in os.walk(root, onerror=lambda _e: None):
        for name in filenames:
            with contextlib.suppress(OSError):
                total += os.lstat(os.path.join(dirpath, name)).st_size
    return total


def apply_scratch_tmp_env(env: MutableMapping[str, str]) -> bool:
    """Point ``TMPDIR``/``TMP``/``TEMP`` in *env* at the scratch dir of ``env["NYVORA_HOME"]``.

    A temp var the user (or the OS: macOS ``/var/folders``, Windows ``%TEMP%``) set is
    respected and nothing changes. A value NYVORA itself exported earlier — recognisable
    because it equals ``NYVORA_SCRATCH_DIR`` — is re-derived, so a child running under another
    profile's home gets that home's scratch dir rather than its parent's. Returns True when
    the vars were (re)written.
    """
    ours = env.get(SCRATCH_DIR_MARKER_ENV, "")
    for key in SCRATCH_TMP_ENV_VARS:
        value = env.get(key, "").strip()
        if value and value != ours:
            return False
    home = env.get("NYVORA_HOME", "").strip()
    try:
        scratch = str(get_scratch_dir(_expand_home(home) if home else get_process_home()))
    except (RuntimeError, OSError):
        # No NYVORA_HOME and no resolvable user home (a child env built from nothing on
        # Windows): there is no scratch dir to point at; the child keeps the OS default.
        return False
    for key in SCRATCH_TMP_ENV_VARS:
        env[key] = scratch
    env[SCRATCH_DIR_MARKER_ENV] = scratch
    return True


def export_scratch_tmp_env() -> bool:
    """Boot hook: apply :func:`apply_scratch_tmp_env` to this process and reset ``tempfile``'s
    cached default so ``tempfile.gettempdir()`` follows. Call again after anything that
    re-homes the process (``--profile`` resolution); a user-set temp var is never overridden,
    and a scratch dir the home already has is offered its hourly prune either way (POSIX only)."""
    changed = apply_scratch_tmp_env(os.environ)
    if changed:
        import tempfile
        tempfile.tempdir = None
    elif sys.platform != "win32":
        # A temp var the user or the OS already set is left alone (macOS exports TMPDIR to every
        # process), so the scratch dir was never asked for above, and nothing else on the boot
        # path asks for it. NYVORA still works in it (the system prompt names it), so an existing
        # one gets its prune here; a home without one is not touched.
        # Not on Windows, where every process lands in this branch (the OS always sets TEMP): a
        # pass holds a file in the home while it runs, and Windows then refuses to rename or
        # delete that home. A helper booted for a profile (plugin host, profile hook) is often
        # followed at once by exactly that. Sessions and the gateway still prune there.
        with contextlib.suppress(RuntimeError, OSError):
            scratch = get_process_home() / "cache" / "scratch"
            if scratch.is_dir():
                _prune_scratch_dir_once(scratch)
    return changed
