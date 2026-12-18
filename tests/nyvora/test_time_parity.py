"""Parity + independence for the nyvora_timeutil migration (ADR-0003).

- Legacy and NYVORA names are the same objects (compat shim).
- Timezone resolution, DST edges, frozen-clock seam, env isolation.
- NYVORA core imports/works without loading nyvora_timeutil at all.
"""

from __future__ import annotations

import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from zoneinfo import ZoneInfo

_SRC = Path(__file__).resolve().parents[2] / "src"
_REPO = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.delenv("NYVORA_TIMEZONE", raising=False)
    monkeypatch.delenv("NYVORA_TIMEZONE", raising=False)
    import nyvora.timeutil as nyvora_timeutil

    nyvora_timeutil.reset_cache()
    yield
    nyvora_timeutil.reset_cache()


def test_same_objects():
    import nyvora.timeutil as ht
    from nyvora.core import timeutil as nt

    for name in ("now", "get_timezone", "get_timezone_name", "reset_cache",
                 "deadline_clock", "safe_strftime", "datetime"):
        assert getattr(ht, name) is getattr(nt, name), name
    assert ht._tz_cache is nt._tz_cache
    assert ht._cache_lock is nt._cache_lock


def test_env_timezone_wins(monkeypatch):
    monkeypatch.setenv("NYVORA_TIMEZONE", "America/New_York")
    import nyvora.timeutil as nyvora_timeutil

    nyvora_timeutil.reset_cache()
    assert nyvora_timeutil.get_timezone_name() == "America/New_York"
    assert nyvora_timeutil.get_timezone() == ZoneInfo("America/New_York")
    current = nyvora_timeutil.now()
    assert current.tzinfo is not None
    assert current.utcoffset() is not None


def test_invalid_timezone_falls_back(monkeypatch):
    monkeypatch.setenv("NYVORA_TIMEZONE", "Not/AZone")
    import nyvora.timeutil as nyvora_timeutil

    nyvora_timeutil.reset_cache()
    assert nyvora_timeutil.get_timezone() is None
    assert nyvora_timeutil.get_timezone_name() == "Not/AZone"
    aware = nyvora_timeutil.now()
    assert aware.tzinfo is not None  # server-local astimezone()


def test_dst_spring_forward(monkeypatch):
    """2026-03-08 02:30 does not exist in America/New_York (spring forward)."""
    monkeypatch.setenv("NYVORA_TIMEZONE", "America/New_York")
    import nyvora.timeutil as nyvora_timeutil

    nyvora_timeutil.reset_cache()
    tz = nyvora_timeutil.get_timezone()
    before = datetime(2026, 3, 8, 1, 30, tzinfo=tz)
    after = datetime(2026, 3, 8, 3, 30, tzinfo=tz)
    assert after.utcoffset() - before.utcoffset() == timedelta(hours=1)


def test_dst_fall_back_ambiguous(monkeypatch):
    """2026-11-01 01:30 occurs twice; fold distinguishes the offsets."""
    monkeypatch.setenv("NYVORA_TIMEZONE", "America/New_York")
    import nyvora.timeutil as nyvora_timeutil

    nyvora_timeutil.reset_cache()
    tz = nyvora_timeutil.get_timezone()
    first = datetime(2026, 11, 1, 1, 30, tzinfo=tz, fold=0)
    second = datetime(2026, 11, 1, 1, 30, tzinfo=tz, fold=1)
    assert second.utcoffset() - first.utcoffset() == timedelta(hours=-1)


def test_frozen_datetime_seam(monkeypatch):
    """The fake_clock idiom: subclassing nyvora_timeutil.datetime freezes now()."""
    import nyvora.timeutil as nyvora_timeutil
    from nyvora.core import timeutil as nt

    frozen = datetime(2026, 1, 2, 9, 0, tzinfo=UTC)

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return frozen.astimezone(tz) if tz is not None else frozen.replace(tzinfo=None)

    monkeypatch.setattr(ht_module := nyvora_timeutil, "datetime", Frozen)
    assert nyvora_timeutil.now() == frozen
    # Single seam by design: the core's now() resolves the class through
    # the compat module, so the freeze intercepts it too — while the
    # core's own `datetime` binding stays the real class.
    assert nt.now() == frozen
    assert nt.datetime is not nyvora_timeutil.datetime


def test_deadline_clock_monotonic():
    import nyvora.timeutil as nyvora_timeutil

    a = nyvora_timeutil.deadline_clock()
    b = nyvora_timeutil.deadline_clock()
    assert b >= a


def test_reset_cache_reresolves(monkeypatch):
    import nyvora.timeutil as nyvora_timeutil

    monkeypatch.setenv("NYVORA_TIMEZONE", "Europe/Berlin")
    nyvora_timeutil.reset_cache()
    assert nyvora_timeutil.get_timezone_name() == "Europe/Berlin"
    monkeypatch.setenv("NYVORA_TIMEZONE", "Asia/Tokyo")
    nyvora_timeutil.reset_cache()
    assert nyvora_timeutil.get_timezone_name() == "Asia/Tokyo"


def test_nyvora_native_without_legacy(tmp_path):
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "from nyvora.core import timeutil as nt\n"
        "assert 'nyvora.timeutil' not in sys.modules, 'legacy clock loaded'\n"
        "assert nt.now().tzinfo is not None\n"
        "print('nyvora-native time OK')\n"
    ) % (str(_SRC),)
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        timeout=120, cwd=str(tmp_path),
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "PYTHONPATH": str(_SRC)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "nyvora-native time OK" in result.stdout


def test_legacy_dotted_name_aliases_renamed_module():
    """P0 fix: `nyvora.core.time` remains importable, and every public
    function it exposes is the identical object served by the renamed
    `nyvora.core.timeutil` (the compat contract is function-level
    identity via rebind; module objects differ by design)."""
    import nyvora.timeutil  # noqa: F401  (registers the aliases)
    from nyvora.core import time as legacy_time
    from nyvora.core import timeutil

    for name in ("now", "get_timezone", "get_timezone_name", "safe_strftime", "deadline_clock"):
        assert getattr(legacy_time, name) is getattr(timeutil, name), name
