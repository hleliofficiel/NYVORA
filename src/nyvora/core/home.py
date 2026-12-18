"""NYVORA core data-home resolution — the primary implementation.

Moved from the foundation constants module under ADR-0003 (owner-approved
2026-12-12): this module is now the source of truth for data-home and
profile path logic. `nyvora.constants` re-exports these names through
the compat shim so every existing importer keeps working byte-for-byte;
the shim is deleted only when its last importer is rewired.

Stdlib-only and import-safe (boot path: launchers, pm). The retired-
profile audit hook stays registered here, exactly as in the foundation
module. State objects (_HOME_KEY_CACHE, memo, pin, warning latch) live
here and are re-exported by the compat module as the same objects, so
legacy writes (`nyvora.constants._default_nyvora_root_memo = None`)
remain visible — see ADR-0003 migration report.

See LICENSE for upstream foundation attribution.
"""

from __future__ import annotations

import contextlib
import contextvars
import errno
import os
import re
import stat
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

_profile_fallback_warned: bool = False

# Resolved-key cache (see home_key). Shared object: the compat module
# re-exports this very dict.
_HOME_KEY_CACHE: dict[str, str] = {}

# Host-pinned identity of the profile this process serves as its own
# (None: follow NYVORA_HOME). See pin_process_home.
_PINNED_PROCESS_HOME: str | None = None

# get_default_root() memo keyed on (native home, expanded NYVORA_HOME).
_default_root_memo: tuple[str, str, Path] | None = None

_DELETED_PROFILES_DIR = ".deleted"
_HOME_MARKERS = ("config.yaml", ".env", "state.db")
_PROFILE_IDENTITY_MARKERS = ("config.yaml", ".env", "SOUL.md", "profile.yaml", "auth.json", "state.db")
PROFILE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
TOMBSTONE_INCOMPLETE = b"incomplete\n"
TOMBSTONE_DELETED = b"deleted\n"
_ENV_REFERENCE = re.compile(r"%([^%]+)%|\$\{([^}]+)\}|\$([A-Za-z0-9_-]+)")

# Install tree root. The foundation file this logic was moved from lives
# at <install_root>/nyvora.constants.py (parents[0]); this file lives at
# src/nyvora/core/home.py (parents[3] == install_root). Same anchor.
_INSTALL_ROOT = Path(__file__).resolve().parents[3]

LOCAL_RUNTIME_ROOT_DIRS: frozenset[str] = frozenset({"models", "runtimes", "node"})
CONNECTOR_DOWNLOADS_SUBDIR = Path("downloads", "connectors")

_RESTORING = contextvars.ContextVar("_RESTORING", default=False)


@contextlib.contextmanager
def restoring_profile_homes():
    """A backup restore in this context writes into retired homes as it did before the guard below: the
    guard does not refuse it and clears no record (which records the restore extracts is up to the
    restore). Other threads and processes are still guarded."""
    token = _RESTORING.set(True)
    try:
        yield
    finally:
        _RESTORING.reset(token)


# ---------------------------------------------------------------------------
# Compat seam (ADR-0003): internal calls resolve through the legacy
# `nyvora.constants` namespace when it is loaded, so existing patches on
# `nyvora.constants.<fn>` (dozens of test sites) keep steering internal
# callers exactly as before the move. Lookup is one sys.modules dict
# read per call site via _compat(); no import at module import time, so
# the isolated bootstrap closure (no compat module) is unaffected.
# ---------------------------------------------------------------------------
def _compat():
    return sys.modules.get("nyvora.constants")


def _via_compat(legacy_name: str, fallback: object) -> object:
    compat = _compat()
    if compat is not None:
        fn = getattr(compat, legacy_name, None)
        if fn is not None:
            return fn
    return fallback


def _call_named_is_deleted(home) -> bool:
    return bool(_via_compat("named_profile_is_deleted", named_profile_is_deleted)(home))


def _call_assert_live(path):
    return _via_compat("assert_named_profile_home_live", assert_named_profile_home_live)(path)


def _call_get_data_home():
    return _via_compat("get_nyvora_home", get_data_home)()


def _call_platform_default_home():
    return _via_compat("_get_platform_default_nyvora_home", get_platform_default_home)()

def _expand_home(path: str) -> Path:
    """Expand environment and user-home syntax in a NYVORA home path."""
    return Path(os.path.expanduser(os.path.expandvars(path)))


def platform_default_home(environ: Mapping[str, str], user_home: Callable[[], Path]) -> Path:
    """The platform default that *environ* names, with the literal data-directory suffix."""
    suffix = environ.get("NYVORA_DATA_DIR_SUFFIX", "")
    if sys.platform == "win32":
        local_appdata = environ.get("LOCALAPPDATA", "").strip()
        base = Path(local_appdata) if local_appdata else user_home() / "AppData" / "Local"
        return base / ("nyvora" + suffix)
    return user_home() / (".nyvora" + suffix)


def get_platform_default_home() -> Path:
    """Return the platform default with the literal data-directory suffix."""
    return platform_default_home(os.environ, Path.home)


def _account_home() -> Path:
    """The OS account's home from the password database, never ``$HOME``: harnesses and profile isolation
    repoint HOME (root under ``sudo`` has uid 0 too, which keeps the #108674 remap). Falls back to the
    shared real-home resolver where pwd cannot answer."""
    try:
        import pwd
        return Path(pwd.getpwuid(os.getuid()).pw_dir)  # windows-footgun: ok — POSIX-only module inside try/except
    except (ImportError, KeyError, OSError, AttributeError):
        return Path(get_real_home())


def account_default_home() -> Path:
    """The platform default of the OS ACCOUNT, never of a foreign process ``HOME``.

    Host service identities (``systemctl --user`` units, LaunchAgents) belong to the account, and their
    definitions are found under the account home. A process started with ``HOME=<scratch>`` used to call
    ``<scratch>/.nyvora`` native, name the bare ``nyvora-gateway`` unit, and stop the account's real
    gateway through it. When the process HOME is the account home the two answers are the same home.
    """
    account = _account_home()
    try:
        same = Path.home().resolve() == account.resolve()
    except (OSError, RuntimeError):
        same = False
    return get_platform_default_home() if same else platform_default_home(os.environ, lambda: account)


def sudo_invoker_default_home() -> Path | None:
    """The invoking user's native ``~/.nyvora`` when this process is root under ``sudo``, else None.

    sudo strips NYVORA_HOME and sets HOME=/root, so the process's own default is root's; the profile
    store and the system service being operated on belong to SUDO_USER.
    """
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return None
    sudo_user = os.environ.get("SUDO_USER", "").strip()
    if not sudo_user or sudo_user == "root":
        return None
    import pwd

    try:
        return Path(pwd.getpwnam(sudo_user).pw_dir) / ".nyvora"
    except KeyError:  # SUDO_USER not in passwd (chroot/container)
        return None


def _apply_pardir(spelled: str) -> str:
    """*spelled* with its ``..`` applied as the OS applies them. POSIX resolves a ``..`` after the
    symlink before it, so a ``..`` that follows a symlink climbs the link's target (that prefix comes
    back realpath'd), and any other ``..`` drops the component before it, which keeps the spelling
    of a symlinked root or ``profiles/`` dir. Windows collapses ``..`` lexically first, as
    ``normpath`` does."""
    if os.name == "nt":
        return os.path.normpath(spelled)
    if "\0" in spelled:
        raise ValueError("embedded null byte")
    path = os.sep
    for part in (spelled if os.path.isabs(spelled) else os.path.join(os.getcwd(), spelled)).split(os.sep):
        if part == os.pardir:
            path = os.path.dirname(os.path.realpath(path) if os.path.islink(path) else path)
        elif part and part != os.curdir:
            path = os.path.join(path, part)
    return path


def _root_of(native_home: Path, env_path: Path | None) -> Path:
    """The root that holds *env_path*: the native home, a custom root, or *env_path* itself."""
    if env_path is None:
        return native_home
    try:
        env_path.resolve().relative_to(native_home.resolve())  # under ~/.nyvora (normal or profile mode)
    except ValueError:  # Docker/custom root: <root>/profiles/<name> -> <root>, else NYVORA_HOME itself
        return profile_layout_root(env_path)
    return native_home


def profile_layout_root(env_path: Path) -> Path:
    """Strip a named-profile suffix without rewriting an unrelated home or a plain root alias."""
    home = _profile_layout_home(env_path)
    return home.parent.parent if home.parent.name == "profiles" else env_path


def profile_layout_name(env_path: Path) -> str | None:
    """The ``<name>`` of the ``profiles/<name>`` suffix :func:`profile_layout_root` strips, or None:
    ``<root>/profiles/x/../w`` and ``<root>/profiles/w/sub/..`` are both ``w``."""
    home = _profile_layout_home(env_path)
    return home.name if home.parent.name == "profiles" else None


def _profile_layout_home(env_path: Path) -> Path:
    """*env_path* with its ``..`` applied as the OS applies them; unchanged without ``..``."""
    if os.pardir in env_path.parts and "\0" not in str(env_path):
        return Path(_apply_pardir(str(env_path)))
    return env_path


def root_for_environment(environ: Mapping[str, str]) -> Path | None:
    """The NYVORA root that a process started with *environ* resolves, or None.

    Applies the root rules of ``get_default_root`` to another process's
    environment. ``%NAME%``, ``${NAME}`` and ``$NAME`` references and a leading
    ``~`` expand from *environ* alone, never from this process. Returns None
    when the answer depends on anything outside *environ*: a relative
    NYVORA_HOME, an undefined variable, or a missing user profile folder.
    """
    names = {key.upper(): value for key, value in environ.items()}
    profile = names.get("USERPROFILE" if sys.platform == "win32" else "HOME", "").strip()

    def user_home() -> Path:
        if not profile:
            raise LookupError("no user profile folder")
        return Path(profile)

    raw = names.get("NYVORA_HOME", "").strip()
    try:
        native_home = platform_default_home(names, user_home)
        if not raw:
            return native_home
        expanded = _ENV_REFERENCE.sub(lambda match: names[match.group(match.lastindex).upper()], raw)
        if expanded == "~" or expanded.startswith(("~/", "~\\")):
            expanded = str(user_home()) + expanded[1:]
    except LookupError:
        return None
    env_path = Path(expanded)
    return _root_of(native_home, env_path) if env_path.is_absolute() else None


def get_home_override() -> str | None:
    """Return the active context-local NYVORA home override, if any.

    Read through ``sys.modules``, not an import: this module is on the boot path (launchers,
    ``nyvora.bootstrap``, ``pm``) and must work alone, including in a checkout an update left
    half-written. Nothing can be bound before ``nyvora.scope`` has finished importing, so while
    it is absent or still initialising (another thread's first import) there is no override."""
    current_state = getattr(sys.modules.get("nyvora.scope"), "current_state", None)
    return (current_state().home or None) if current_state is not None else None


def _warn_profile_fallback_once() -> None:
    """Warn once when NYVORA_HOME is unset but a non-default profile is sticky-active (wrong fallback)."""
    global _profile_fallback_warned
    if _profile_fallback_warned:
        return
    # Latch on the FIRST check regardless of outcome (one-shot contract). Previously the latch
    # was only set on the warning branch, so with no active_profile (or "default") the stat +
    # read re-ran on every get_data_home() call (#90065).
    _profile_fallback_warned = True
    try:
        fallback_home = _call_platform_default_home()
        active_path = fallback_home / "active_profile"
        active = active_path.read_text(encoding="utf-8").strip() if active_path.exists() else ""
    except (UnicodeDecodeError, OSError):
        active = ""
    if active and active != "default":
        # Direct stderr, not logging: runs at import time (often before logging is
        # configured) and root-logger propagation would double-emit.
        msg = (
            f"[NYVORA_HOME fallback] NYVORA_HOME is unset but active "
            f"profile is {active!r}. Falling back to {fallback_home}, which "
            f"is the DEFAULT profile — not {active!r}. Any data this "
            f"process writes will land in the wrong profile. The "
            f"subprocess spawner should pass NYVORA_HOME explicitly "
            f"(see issue #18594)."
        )
        with contextlib.suppress(Exception):
            sys.stderr.write(msg + "\n")
            sys.stderr.flush()


def get_data_home() -> Path:
    """NYVORA home: context-local override → ``NYVORA_HOME`` env var → platform default."""
    override = get_home_override()
    if override:
        return Path(override)  # Bound profile directories are literal; expand at the input boundary.
    if not os.environ.get("NYVORA_HOME", "").strip():
        _warn_profile_fallback_once()
    return get_process_home()


# Resolved keys, keyed by the path string that was handed in. Path.resolve()
# is a filesystem call, and this function sits under every ToolRegistry
# lookup through current_scope_key(), so without this the registry pays a
# syscall per lookup. A process only ever sees a handful of home paths, so
# the dict stays tiny. Only paths that really exist are stored, see below.


def home_key(path: str | Path | None = None) -> str:
    """Stable registry key for a NYVORA home/profile dir.

    ``strict=False`` so profiles whose directories don't exist yet still get a key.

    The resolved value is remembered per input path. A directory that does
    not exist yet is resolved without touching the cache, because the answer
    can change once it is created (e.g. part of the path turns out to be a symlink).
    """
    candidate = Path(path) if path is not None else get_data_home()
    raw = str(candidate)
    cached = _HOME_KEY_CACHE.get(raw)
    if cached is not None:
        return cached
    expanded = candidate.expanduser()
    try:
        resolved = expanded.resolve(strict=True)
    except OSError:
        # Not on disk yet: lenient resolve, not stored, so the real answer is
        # picked up once the directory appears.
        return os.path.normcase(str(expanded.resolve(strict=False)))
    key = os.path.normcase(str(resolved))
    _HOME_KEY_CACHE[raw] = key
    return key


def reset_home_key_cache() -> None:
    """Forget every remembered home key (for tests that move a home dir on disk)."""
    _HOME_KEY_CACHE.clear()


def get_process_home() -> Path:
    """NYVORA home of the running process, ignoring task overrides.

    For process-level assets (theme YAML, dashboard plugin manifests) that must stay visible while a
    request is scoped to another profile (e.g. embedded ``/chat`` under ``--open-profile``). Follows
    ``NYVORA_HOME`` live on purpose: routed-profile DECISIONS compare against
    :func:`get_routing_process_home` instead (#119242).
    """
    val = os.environ.get("NYVORA_HOME", "").strip()
    return _expand_home(val) if val else get_platform_default_home()


# Host-pinned identity of the profile this process serves as its own (None: follow NYVORA_HOME).


def pin_process_home(path: str | Path | None) -> None:
    """Pin the home this process serves as its own profile, for "is this task routed?" decisions.

    An embedding host that serves several profiles and mirrors the active turn's profile into
    ``os.environ["NYVORA_HOME"]`` for legacy readers (NYVORA WebUI) otherwise makes every turn's own
    profile look like the launch profile: ``agent.secret_scope.serves_routed_profile()`` turns
    False and that turn's MCP connections fall back to bare, cross-profile names; the sibling
    launch-home checks (``profile_env.is_process_home``, ``terminal_backends.local._is_routed_home``,
    ``nyvora.cli.env_loader._process_nyvora_home``) misjudge the same way. ``None`` clears the pin.

    Process-global on purpose: it names the process's own identity, not a per-task value. It is NOT
    folded into :func:`get_process_home`: :func:`get_data_home` falls back to that for
    tasks carrying no override, and the host's mirror exists precisely so those readers see the
    served profile. Hosts that never mutate ``NYVORA_HOME`` need not call this (no-op).
    """
    global _PINNED_PROCESS_HOME
    _PINNED_PROCESS_HOME = None if path is None else str(path)


def process_home_is_pinned() -> bool:
    return _PINNED_PROCESS_HOME is not None


def get_routing_process_home() -> Path:
    """Launch home for routed-profile decisions: the pinned home, else :func:`get_process_home`."""
    pinned = _PINNED_PROCESS_HOME
    return _expand_home(pinned) if pinned else get_process_home()


# NYVORA-managed runtime downloads at the root of a home (GGUF models, llama.cpp runtimes,
# managed Node): re-downloadable on demand and routinely tens to hundreds of GB. Shared by
# ``nyvora backup`` (excludes them) and ``profile create --clone-all`` (skips them from the
# default profile) so the two lists cannot drift apart.


def get_default_root(*, home: str | Path | None = None) -> Path:
    """Root of an explicit home, or the process home when none is supplied."""
    global _default_root_memo
    native_home = _call_platform_default_home()
    env_home = str(home).strip() if home is not None else os.environ.get("NYVORA_HOME", "").strip()
    env_path = _expand_home(env_home) if env_home else None
    memo_key = (str(native_home), str(env_path) if env_path is not None else "")
    memo = _default_root_memo
    if memo is not None and memo[:2] == memo_key:
        return memo[2]
    result = _root_of(native_home, env_path)
    _default_root_memo = (*memo_key, result)
    return result


# Tombstone lives beside the profile dir (not inside) so a stale mkdir or rmtree cannot erase it.


def _is_profiles_root(profiles_dir: Path) -> bool:
    """True when *profiles_dir* is provably ``<nyvora-home>/profiles``.

    Accepts the classic ``~/.nyvora`` layout, a root carrying NYVORA-home marker files, a
    ``profiles/.deleted`` tombstone dir (only ``profile delete`` creates it), or the default root.
    """
    root = profiles_dir.parent
    if root.name == ".nyvora":
        return True
    try:
        if (profiles_dir / _DELETED_PROFILES_DIR).is_dir() or any(
            (root / marker).exists() for marker in _HOME_MARKERS
        ):
            return True
    except OSError:
        pass
    try:
        return root.resolve(strict=False) == get_default_root().resolve(strict=False)
    except OSError:
        return False


def named_profile_home(path: str | Path) -> Path | None:
    """Return ``<root>/profiles/<name>`` when *path* is that home or under it.

    Requires ``<name>`` not to start with ``.`` and the ``profiles`` parent to be a real NYVORA home;
    a default home whose path merely contains a ``profiles`` segment is not a named profile.
    """
    current = path if isinstance(path, Path) else Path(path)  # the caller's own: mkdir reads its parts next
    if os.pardir in current.parts and "\0" not in str(current):  # x/../w is w: the walk reads parents as text
        current = Path(_apply_pardir(str(current)))
    for candidate in (current, *current.parents):
        if (candidate.parent.name == "profiles" and not candidate.name.startswith(".")
                and _is_profiles_root(candidate.parent)):
            return candidate
        if candidate.name == ".nyvora":  # default home: a coincidental profiles/ ancestor is not a root
            return None
    return None


def profile_name_for_home(path: str | Path | None) -> str | None:
    """Return the canonical profile id owning *path*, or ``None`` when it is not a profile home.

    The default home is the NYVORA root itself, so its basename is an installation detail (``.nyvora``
    on POSIX and commonly ``nyvora`` on Windows), not the profile id ``default``.
    """
    if path is None or not str(path).strip():
        return None
    current = Path(path).expanduser()
    try:
        if os.pardir in current.parts:  # x/../w is w, never x: the walk below reads parents lexically
            current = Path(_apply_pardir(str(current)))
        default_root = get_default_root()
        for candidate in (current, current.resolve(strict=False)):
            if candidate == default_root or candidate == default_root.resolve(strict=False):
                return "default"
            named = named_profile_home(candidate)
            if named is not None:
                return named.name
            # A stored profile home is authoritative: its owner already resolved it, so the
            # <root>/profiles/<name> shape names the profile even when <root> carries no markers.
            if candidate.parent.name == "profiles" and not candidate.name.startswith("."):
                return candidate.name
    except (OSError, RuntimeError, ValueError):
        return None
    return None


def profile_tombstone_path(profile_home: Path) -> Path:
    return profile_home.parent / _DELETED_PROFILES_DIR / profile_home.name


def archived_tombstone_name(parts: tuple[str, ...]) -> str | None:
    """The profile name a backup member's normalized *parts* record as deleted or renamed, else None."""
    return parts[2] if len(parts) == 3 and parts[:2] == ("profiles", _DELETED_PROFILES_DIR) else None


def named_profile_is_deleted(profile_home: str | Path) -> bool:
    return profile_tombstone_path(Path(profile_home)).exists()


# A directory under profiles/ is a profile only when something identifies it as one.
# Runtime side-effects (cron heartbeats, log rotation, caches) create dirs that carry
# none of these; a pre-tombstone ghost shell or a stray infrastructure dir must never be
# listed, served, ticked, or seeded with the default install's credentials.


def named_profile_has_identity(profile_home: str | Path) -> bool:
    # A dangling symlinked marker (clone/migration leftover) is still an identity claim:
    # ``is_file()`` follows links, so it alone would make such a profile unlistable.
    home = Path(profile_home)
    return any((home / marker).is_file() or (home / marker).is_symlink() for marker in _PROFILE_IDENTITY_MARKERS)


def named_profile_has_servable_identity(profile_home: str | Path) -> bool:
    """Stricter than :func:`named_profile_has_identity`: is this dir a profile a host should change
    its own posture for?

    An EMPTY ``.env`` is all a crashed ``nyvora profile create`` leaves behind, and it is enough for
    ``named_profile_has_identity``. Listing such a shell is harmless; counting it as a second tenant
    is not — it flips the whole host's credential reads fail-closed at the next boot. Every other
    marker, and a non-empty or symlinked ``.env``, still counts.
    """
    home = Path(profile_home)
    for marker in _PROFILE_IDENTITY_MARKERS:
        path = home / marker
        if path.is_symlink():
            return True
        try:
            if path.is_file() and (marker != ".env" or path.stat().st_size > 0):
                return True
        except OSError:
            continue
    return False


def named_profile_is_live(profile_home: str | Path) -> bool:
    """A resolvable named profile: an existing dir with identity that has not been deleted.
    ``-p``/``--profile`` resolution and ``profile_exists`` share this so a stale ghost shell can
    never be started as a backend (whose ``ensure_nyvora_home`` would rebuild the full tree)."""
    home = Path(profile_home)
    return home.is_dir() and named_profile_has_identity(home) and not named_profile_is_deleted(home)


# A tombstone's record: a delete still under way (or interrupted), or one whose rmtree finished.


def named_profile_delete_incomplete(profile_home: str | Path) -> bool:
    """A tombstoned home left by a delete, even if rmtree already removed its identity files."""
    home = Path(profile_home)
    if not home.is_dir() or not named_profile_is_deleted(home):
        return False
    if named_profile_has_identity(home):  # legacy tombstones from before delete recorded its state
        return True
    try:  # only a record that reads as a finished delete may be replaced as a shell
        return profile_tombstone_path(home).read_bytes().strip() != TOMBSTONE_DELETED.strip()
    except OSError:
        return True


def mark_named_profile_deleted(profile_home: str | Path, *, incomplete: bool = False) -> None:
    marker = profile_tombstone_path(Path(profile_home))
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_bytes(TOMBSTONE_INCOMPLETE if incomplete else TOMBSTONE_DELETED)


def clear_named_profile_deleted(profile_home: str | Path) -> None:
    profile_tombstone_path(Path(profile_home)).unlink(missing_ok=True)


def _refuse_retired_profile_home(event: str, args: tuple) -> None:
    """Audit hook: an ``os.mkdir`` in this process does not create a missing named profile home of this
    process's root whose delete or rename left its record in ``profiles/.deleted/``. ``Path.mkdir``,
    ``os.makedirs``, ``shutil.copytree`` and ``make_user_dir`` all end in ``os.mkdir``, so a writer still
    bound to the old home gets ``FileNotFoundError`` for an absolute or cwd-relative path, within the
    limits below. Best effort, not a security boundary: when this root cannot be read it allows the
    mkdir. Create, import and distribution install clear the record when they bring a name back, as
    before this guard. A backup restore runs with the guard off
    (:func:`restoring_profile_homes`), as before it. Only this process's own root is guarded. Not
    covered: a ``dir_fd``-relative mkdir, a path through a symlink to ``profiles/`` under another name, a
    process that never imports this module, and a delete that lands between this check and the mkdir.
    A home one of those makes keeps its record: list and serve skip
    it, and create replaces it after a delete when it holds no identity files, else (and always after a
    rename) names it as an unfinished delete.

    Installed at import, the one side effect besides tool registration that AGENTS.md allows: it guards
    every process that imports this module, where an explicit install per entry point would leave each
    entry point that misses it unguarded."""
    if event != "os.mkdir" or _RESTORING.get():
        return
    try:
        path = os.fsdecode(args[0])
    except TypeError:
        return
    if os.path.isabs(path):
        if "profiles" not in path:  # fast path: most mkdirs are nowhere near a profiles dir
            return
    elif args[2] != -1:  # relative to a dir_fd; no NYVORA creator uses one
        return
    raw, path = path, os.path.normpath(os.path.abspath(path))
    if os.name != "nt" and os.pardir in raw.split(os.sep):  # Windows collapses it first, as normpath did
        path = _apply_pardir(raw)
    parent, name = os.path.split(path)
    if os.path.basename(parent) != "profiles" or name.startswith(".") or not name:
        return
    home = Path(path)  # an existing home is left to EEXIST: an unfinished delete keeps its home and record
    if (not os.path.lexists(path) and os.path.lexists(profile_tombstone_path(home))
            and named_profile_home(home) == home and _is_this_root(os.path.dirname(parent))):
        raise FileNotFoundError(errno.ENOENT, f"Profile '{name}' was deleted or renamed; create it again with "
                                f"`nyvora profile create {name}`", path)


def _is_this_root(root: str) -> bool:
    """*root* is this process's NYVORA root, through any symlink: a ``profiles/.deleted`` tree elsewhere
    (a user's own project, another install) is not this guard's to refuse."""
    try:
        return os.path.samefile(root, get_default_root())
    except (OSError, RuntimeError, ValueError):
        return False


if not getattr(sys, "_nyvora_retired_profile_guard", False):  # once per process: tests reload this module
    sys.addaudithook(_refuse_retired_profile_home)
    sys._nyvora_retired_profile_guard = True  # ty: ignore[missing-attribute] -- a per-process marker that survives reloads


def assert_named_profile_home_live(path: str | Path) -> Path | None:
    """Refuse missing or tombstoned named profile homes; return the named home owning *path*
    (``None`` for a default or custom home), so a caller acting on it never classifies twice."""
    home = named_profile_home(path)
    if home is not None and (_call_named_is_deleted(home) or not home.exists()):
        raise FileNotFoundError(
            f"Named profile home does not exist: {home}. "
            "Create the profile explicitly before using it."
        )
    return home


def mkdir_under_home(path: str | Path) -> Path:
    """Create *path*, but never materialize a deleted/missing named profile.

    A named home is never created, even when a delete or rename lands after the liveness check:
    a descendant then raises ``FileNotFoundError``, and the home as *path* is left missing for the
    caller's write to fail. Default and custom homes keep ``parents=True``; a *path* spelled through
    ``..`` is created as :func:`_mkdir_through_pardir` walks it, so the ``..`` cannot reach another profile.
    """
    target = Path(path)
    home = _call_assert_live(target)
    # Lazy so this module still imports alone; nyvora.dir_acl (stdlib only) ships beside it in every
    # closure that creates home dirs, and a missing copy fails loudly instead of silently skipping the
    # elevated grant (tests/pm/test_bootstrap_import_closure.py).
    from nyvora.dir_acl import make_user_dir, repair_user_dir
    if os.pardir in target.parts:  # with or without a named home: parents=True would make a missing one
        _mkdir_through_pardir(home, target)
    elif home is None:
        make_user_dir(target, parents=True, exist_ok=True)
    elif target != home:
        _mkdir_below_home(home, target)
    else:
        try:
            is_dir = stat.S_ISDIR(home.stat().st_mode)
        except FileNotFoundError:
            return target
        if not is_dir:
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(home))
        repair_user_dir(home)
    return target


def _mkdir_below_home(home: Path, path: Path) -> None:
    """Create *path* leaf first, its missing parents likewise, never *home* itself."""
    from nyvora.dir_acl import make_user_dir
    try:
        make_user_dir(path, exist_ok=True)
    except FileNotFoundError:
        if path.parent == home:
            raise
        _mkdir_below_home(home, path.parent)
        if path.name != "..":  # ``missing/..`` is the dir this walk just reached, already handled
            make_user_dir(path, exist_ok=True)


def _mkdir_through_pardir(home: Path | None, path: Path) -> None:
    """:func:`_mkdir_below_home` for a *path* spelled through ``..``.

    A directory not plainly below *home* (spelled through ``..``, or reached by climbing one) is judged
    where mkdir puts it: never inside a missing or retired named profile, and a named home itself is
    only found, never made, so ``profiles/w/../gone/sub`` and ``profiles/gone/../w/sub`` never create
    ``gone``. Once the climb is plainly below *home*, the rest is :func:`_mkdir_below_home`'s."""
    from nyvora.dir_acl import make_user_dir, repair_user_dir
    if home is not None and os.pardir not in path.parts and home in path.parents:
        _mkdir_below_home(home, path)
        return
    if path.name != os.pardir:
        landed = Path(_apply_pardir(str(path))) if os.pardir in path.parts else path
        if _call_assert_live(path) == landed:
            if os.path.isdir(path):  # found, not made: repaired as the direct spelling repairs it
                repair_user_dir(path)
                return
            if os.path.exists(path):
                raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(path))
            raise FileNotFoundError(errno.ENOENT, "the way to this named profile home is a missing directory",
                                    str(path))
    try:
        make_user_dir(path, exist_ok=True)
    except FileNotFoundError:
        if path.parent in (home, path):  # path: a root that is missing (an unmounted drive) has no parent
            raise
        _mkdir_through_pardir(home, path.parent)
        if path.name != os.pardir:  # ``missing/..`` is the dir this walk just reached, already handled
            make_user_dir(path, exist_ok=True)


def _packaged_dir(env_var: str, default: Path | None, subdir: str) -> Path:
    """Resolve a package-manager-relocatable directory.

    Order: *env_var* (Nix wrapper / explicit override) → caller ``default`` (source checkout) →
    ``<NYVORA_HOME>/<subdir>``.
    """
    override = os.getenv(env_var, "").strip()
    return Path(override) if override else default if default is not None else get_data_home() / subdir


def get_optional_skills_dir(default: Path | None = None) -> Path:
    """Return the optional-skills directory, honoring package-manager wrappers."""
    return _packaged_dir("NYVORA_OPTIONAL_SKILLS", default, "optional-skills")


def get_bundled_skills_dir(default: Path | None = None) -> Path:
    """Return the bundled skills directory, honoring package-manager wrappers (``NYVORA_BUNDLED_SKILLS``)."""
    return _packaged_dir("NYVORA_BUNDLED_SKILLS", default, "skills")


def get_subdir(new_subpath: str, old_name: str, *, home: Path | None = None) -> Path:
    """Resolve a NYVORA subdirectory, honouring a populated legacy ``<old_name>/`` (no migration).

    An empty legacy dir does NOT count (install scaffolds, manual mkdir) so it cannot shadow the new path.

    A bare empty ``<old_name>/`` directory does **not** count as "the legacy install is in use" — install
    scaffolds, manual ``mkdir`` work, and cleared-then-abandoned locations all create empty stubs that would
    otherwise silently shadow real data populated at ``<new_subpath>/``. See #27602 for the pairing-store
    regression where a dormant empty ``pairing/`` orphaned approved-user data in ``platforms/pairing/``.
    """
    home = home or get_data_home()
    old_path = home / old_name
    return old_path if _legacy_path_has_content(old_path) else home / new_subpath


def iter_node_dirs(home: Path | None = None) -> list[Path]:
    """Historical layout for old-updater diagnostics, never runtime selection."""
    node_dir = (home or get_data_home()) / "node"
    return [node_dir, node_dir / "bin"] if sys.platform == "win32" else [node_dir / "bin", node_dir]


def _legacy_path_has_content(path: Path) -> bool:
    """True iff *path* is a non-directory file or a populated directory.

    Non-not-found ``OSError`` means "assume occupied" (never orphan legacy data). Symlinks are
    judged on their target; a dangling one does NOT count.
    """
    try:
        st = path.lstat()
        if stat.S_ISLNK(st.st_mode):
            st = path.stat()  # judge a symlink on its target; dangling → FileNotFoundError
    except FileNotFoundError:
        return False
    except OSError:  # e.g. PermissionError on a parent: assume occupied
        return True
    if not stat.S_ISDIR(st.st_mode):
        return True
    try:
        next(path.iterdir())
    except StopIteration:
        return False
    except OSError:
        pass
    return True


def display_home(home: Path | None = None) -> str:
    """User-facing ``~/`` display string for NYVORA_HOME (``~/.nyvora/profiles/coder``).

    ``home`` overrides the lookup for callers that run before the CLI has applied the sticky
    ``active_profile`` (``get_data_home()`` would emit the wrong-profile fallback warning there).
    """
    if home is None:
        home = _call_get_data_home()
    try:  # as_posix(): str() on Windows yields chimeras like ~/AppData\Local\nyvora/skills/
        return "~/" + home.relative_to(Path.home()).as_posix()
    except ValueError:
        return str(home)


def profile_cli_selector() -> str:
    """``-p <name> `` (trailing space) pinning copy-pasteable ``nyvora ...`` guidance to the
    active profile: a bare ``nyvora`` follows the sticky ``active_profile`` file, which can name a
    different database than the one that failed (#105887). A named profile gets ``-p <name> ``;
    the root home (``default``, including a custom NYVORA_HOME root) gets ``-p default `` only
    while another profile is sticky, else ``""``. A home outside any root's profile tree gets
    ``""`` (only NYVORA_HOME names it)."""
    name = profile_name_for_home(get_data_home())
    if name != "default":
        return f"-p {name} " if name else ""
    try:  # the file the CLI's own -p pre-parse reads (nyvora.cli.main._apply_profile_override)
        sticky = (get_default_root() / "active_profile").read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeDecodeError):
        sticky = ""
    return "-p default " if sticky and sticky != "default" else ""


def secure_parent_dir(path: Path) -> None:
    """Chmod ``0o700`` on *path*'s parent, refusing ``/`` and top-level dirs (misresolved NYVORA_HOME)."""
    parent = path.parent.resolve()
    if parent == Path("/") or len(parent.parts) < 3:
        return
    # Refuse the install tree: chmod 0700 breaks nyvora-user traversal in Docker (UID 10000).
    # A credential file here means NYVORA_HOME misresolved; surface it (caused production lockouts).
    # See #25821, #93050.
    if parent == _INSTALL_ROOT or _INSTALL_ROOT in parent.parents:
        import logging

        logging.getLogger(__name__).warning(
            "Not restricting permissions on %s: it is inside the "
            "nyvora-agent install directory (%s). Credential files are "
            "normally stored under the nyvora home directory instead.", parent, _INSTALL_ROOT,
        )
        return
    with contextlib.suppress(OSError):
        os.chmod(parent, 0o700)


def _norm_home_path(path: str | None) -> str:
    """Return a comparable absolute path string, or ``""`` for empty input."""
    raw = (path or "").strip()
    if not raw:
        return ""
    try:
        return os.path.normcase(os.path.abspath(os.path.expanduser(raw)))
    except Exception:
        return os.path.normcase(raw)


def _profile_home_path(env: dict[str, str] | None = None) -> str | None:
    """Return ``{NYVORA_HOME}/home`` when the profile-home directory exists."""
    nyvora_home = get_home_override() or (env or {}).get("NYVORA_HOME") or os.getenv("NYVORA_HOME")
    if not nyvora_home:
        return None
    profile_home = str(_expand_home(nyvora_home) / "home")
    return profile_home if os.path.isdir(profile_home) else None


def _is_profile_home(candidate: str | None, profile_home: str | None) -> bool:
    return bool(candidate and profile_home and _norm_home_path(candidate) == _norm_home_path(profile_home))


def _env_get(env: dict[str, str], key: str, default: str = "") -> str:
    """Stripped *key* from *env*, falling back to the process environment."""
    return str(env.get(key) or os.getenv(key, default)).strip()


def _iter_real_home_candidates(env: dict[str, str] | None = None) -> list[str]:
    """Return likely OS-user home candidates in trust order."""
    env = env or {}
    candidates = [_env_get(env, "NYVORA_REAL_HOME"), _env_get(env, "HOME")]
    with contextlib.suppress(Exception):
        import pwd
        candidates.append(pwd.getpwuid(os.getuid()).pw_dir.strip())  # windows-footgun: ok — POSIX-only module inside try/except
    candidates.append(_env_get(env, "USERPROFILE"))
    drive, path = _env_get(env, "HOMEDRIVE"), _env_get(env, "HOMEPATH")
    if drive and path:
        candidates.append(f"{drive}{path}" if path.startswith(("\\", "/")) else os.path.join(drive, path))
    expanded = os.path.expanduser("~")
    if expanded != "~":
        candidates.append(expanded)
    return [c for c in candidates if c]


def get_real_home(env: dict[str, str] | None = None) -> str:
    """The OS user's real home, avoiding the NYVORA profile HOME.

    ``HOME`` belongs to the OS account and external CLIs keeping credentials under ``~``; a parent
    already running with ``HOME={NYVORA_HOME}/home`` is repaired back when possible.
    """
    profile_home = _profile_home_path(env)
    seen: set[str] = set()
    for candidate in _iter_real_home_candidates(env):
        key = _norm_home_path(candidate)
        if not key or key in seen:
            continue
        seen.add(key)
        if not _is_profile_home(candidate, profile_home):
            return candidate
    import tempfile
    try:
        return tempfile.gettempdir()
    except (RuntimeError, OSError):
        # no HOME/USERPROFILE at all (env-less child on Windows): tempfile cannot expand ``~``
        return "/tmp"  # no-tmp: ok — last-resort fallback for an env with no home; not a write target we choose


def get_config_path() -> Path:
    """Return the path to ``config.yaml`` under NYVORA_HOME."""
    return get_data_home() / "config.yaml"


def get_skills_dir() -> Path:
    """Return the path to the skills directory under NYVORA_HOME."""
    return get_data_home() / "skills"


def get_env_path() -> Path:
    """Return the path to the ``.env`` file under NYVORA_HOME."""
    return get_data_home() / ".env"


# Retired-profile mkdir guard, installed at import exactly as the
# foundation module installed it (once per process; survives reloads of
# the compat module because the marker lives on sys, and this module is
# imported once per process under its nyvora.core.home identity).
if not getattr(sys, "_nyvora_retired_profile_guard", False):
    sys.addaudithook(_refuse_retired_profile_home)
    sys._nyvora_retired_profile_guard = True  # ty: ignore[missing-attribute] -- a per-process marker that survives reloads
