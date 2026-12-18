"""NYVORA process bootstrap: resolve the NYVORA data home before NYVORA reads it.

NYVORA AGENT is built on the NYVORA Agent foundation (MIT, © Nous Research). This module is the
single place where NYVORA-specific environment rules are applied. It is stdlib-only and must
run before any other NYVORA module is imported, so that every existing ``NYVORA_HOME`` reader
(``nyvora.constants.get_nyvora_home()`` and direct ``os.environ`` reads) sees the NYVORA home.

Rules (see .nyvora/decisions/ADR-0002.md):

* ``NYVORA_HOME`` set and non-empty  -> it is the data home. ``NYVORA_HOME`` is set to it only
  when ``NYVORA_HOME`` is not already set (an explicit ``NYVORA_HOME`` always wins, so an
  operator can point NYVORA at any directory deliberately).
* ``NYVORA_HOME`` unset, launched via the ``nyvora`` command -> default ``~/.nyvora``.
  ``NYVORA_HOME`` is set to it only when neither variable is set.
* Launched via the ``nyvora`` command -> this module is not used; upstream behaviour is unchanged.

Nothing here reads, copies, migrates or deletes data under ``~/.nyvora``.
"""

from __future__ import annotations

import os
from collections.abc import MutableMapping
from pathlib import Path

NYVORA_HOME_ENV = "NYVORA_HOME"
NYVORA_LAUNCHED_ENV = "NYVORA_LAUNCHED"
NYVORA_DEFAULT_DIRNAME = ".nyvora"


def is_nyvora_launch(environ: MutableMapping[str, str] | None = None) -> bool:
    """Whether this process was launched through the ``nyvora`` command.

    User-facing surfaces consult this once they are built (banner, parser,
    default skin) so a NYVORA launch presents NYVORA while a plain
    ``nyvora`` launch keeps the upstream presentation unchanged. Detection
    relies only on the marker set by :func:`main_for_nyvora_command` — never
    on ``NYVORA_HOME`` alone, which an operator may point at a custom
    directory for either command.
    """
    env = os.environ if environ is None else environ
    return env.get(NYVORA_LAUNCHED_ENV, "").strip() == "1"


def default_nyvora_home(user_home: Path | None = None) -> Path:
    """Default NYVORA data directory (``~/.nyvora``)."""
    base = user_home if user_home is not None else Path.home()
    return base / NYVORA_DEFAULT_DIRNAME


def resolve_nyvora_home(environ: MutableMapping[str, str] | None = None,
                        user_home: Path | None = None) -> Path:
    """Return the NYVORA data home that applies to *environ*, without modifying it."""
    env = os.environ if environ is None else environ
    raw = env.get(NYVORA_HOME_ENV, "").strip()
    if raw:
        return Path(os.path.expanduser(os.path.expandvars(raw)))
    return default_nyvora_home(user_home)


def apply_nyvora_environment(environ: MutableMapping[str, str] | None = None,
                             user_home: Path | None = None) -> Path:
    """Apply NYVORA home rules to *environ* and return the effective data home.

    Idempotent: calling it twice yields the same result and does not overwrite an explicit
    ``NYVORA_HOME``.
    """
    env = os.environ if environ is None else environ
    home = resolve_nyvora_home(env, user_home)
    env.setdefault(NYVORA_HOME_ENV, str(home))
    env[NYVORA_LAUNCHED_ENV] = "1"
    if not env.get(NYVORA_HOME_ENV, "").strip():
        env[NYVORA_HOME_ENV] = str(home)
    return home


def main_for_nyvora_command() -> None:
    """Entry point for the ``nyvora`` console script."""
    apply_nyvora_environment()
    # Import only after the environment is in place, so NYVORA modules see the NYVORA home.
    from nyvora.cli.main import main as _cli_main

    _cli_main()
