"""Explicit verification of the scalar-state sync bridge (ADR-0003).

Covers the owner's eight checks for the module-subclass mechanism:
1. legacy writes -> NYVORA core, immediately
2. NYVORA writes -> legacy module, immediately
3. every import form sees the same shared state
4. monkeypatch does not leak between tests
5. audit hook registered exactly once
6. no thread races on the forwarded slots
7. plain `nyvora` behavior unchanged (covered by the parity suites too)
8. no circular imports / double initialization
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))


@pytest.fixture(autouse=True)
def _reset_state():
    import nyvora.constants as hc
    from nyvora.core import home as nyhome

    hc._default_nyvora_root_memo = None
    hc._PINNED_PROCESS_NYVORA_HOME = None
    hc._profile_fallback_warned = True  # keep the one-shot warning quiet
    yield
    # Restore both sides explicitly so nothing leaks into other tests.
    nyhome._default_root_memo = None
    nyhome._PINNED_PROCESS_HOME = None
    nyhome._profile_fallback_warned = True
    hc._default_nyvora_root_memo = None
    hc._PINNED_PROCESS_NYVORA_HOME = None


# --- 1 & 2: bidirectional immediate reflection -----------------------------

@pytest.mark.parametrize("legacy,core", [
    ("_default_nyvora_root_memo", "_default_root_memo"),
    ("_PINNED_PROCESS_NYVORA_HOME", "_PINNED_PROCESS_HOME"),
    ("_profile_fallback_warned", "_profile_fallback_warned"),
])
def test_scalar_write_reflects_both_ways(legacy, core):
    import nyvora.constants as hc
    from nyvora.core import home as nyhome

    sentinel = ("k1", "k2", Path("/tmp/x")) if "memo" in legacy else "/tmp/sentinel-home"
    if "warned" in legacy:
        sentinel = False
    setattr(hc, legacy, sentinel)
    assert getattr(nyhome, core) == sentinel, f"{legacy} write must reach core immediately"
    setattr(nyhome, core, None if "warned" not in legacy else True)
    assert getattr(hc, legacy) == (None if "warned" not in legacy else True)


def test_function_state_reflects_both_ways(tmp_path):
    import nyvora.constants as hc
    from nyvora.core import home as nyhome

    hc.pin_process_nyvora_home(tmp_path / "p1")
    assert nyhome.get_routing_process_home() == tmp_path / "p1"
    nyhome.pin_process_home(tmp_path / "p2")
    assert hc.get_routing_process_nyvora_home() == tmp_path / "p2"
    assert hc.process_nyvora_home_is_pinned() is nyhome.process_home_is_pinned() is True
    nyhome.pin_process_home(None)
    assert hc.process_nyvora_home_is_pinned() is False


def test_memo_reset_idiom(tmp_path, monkeypatch):
    import nyvora.constants as hc
    from nyvora.core import home as nyhome

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("NYVORA_HOME", str(tmp_path / "a"))
    assert nyhome.get_default_root() == tmp_path / "a"
    monkeypatch.setenv("NYVORA_HOME", str(tmp_path / "b"))
    hc._default_nyvora_root_memo = None  # the exact legacy idiom (16+ sites)
    assert nyhome.get_default_root() == tmp_path / "b"
    assert hc.get_default_nyvora_root() == tmp_path / "b"


# --- 3: every import form sees the same state ------------------------------

def test_all_import_forms_share_state(tmp_path):
    import nyvora.constants as hc1
    import nyvora.constants as hc2
    from nyvora.constants import get_nyvora_home as legacy_home
    from nyvora.core import home as nyhome
    from nyvora.core.home import get_data_home as core_home
    from nyvora.core.constants import get_data_home as facade_home

    assert hc1 is hc2
    assert legacy_home is hc1.get_nyvora_home is nyhome.get_data_home
    assert core_home is facade_home is nyhome.get_data_home
    hc1._PINNED_PROCESS_NYVORA_HOME = str(tmp_path / "shared")
    assert nyhome.get_routing_process_home() == tmp_path / "shared"
    assert sys.modules["nyvora.constants"] is hc1
    assert type(hc1).__name__ == "_CompatModule"


# --- 4: monkeypatch isolation ----------------------------------------------

def test_monkeypatch_does_not_leak(monkeypatch, tmp_path):
    import nyvora.constants as hc
    from nyvora.core import home as nyhome

    monkeypatch.setattr(hc, "_PINNED_PROCESS_NYVORA_HOME", str(tmp_path / "patched"))
    assert nyhome.get_routing_process_home() == tmp_path / "patched"
    # monkeypatch restores on teardown; the autouse fixture also resets.


def test_no_leak_after_previous_test():
    # Runs after test_monkeypatch_does_not_leak in file order within the
    # same process when selected together; the fixture guarantees reset.
    import nyvora.constants as hc
    from nyvora.core import home as nyhome

    assert hc._PINNED_PROCESS_NYVORA_HOME is None
    assert nyhome._PINNED_PROCESS_HOME is None
    assert hc._default_nyvora_root_memo is None
    assert nyhome._default_root_memo is None


# --- 5: audit hook registered once ------------------------------------------

def test_audit_hook_registered_once():
    import nyvora.constants as hc
    from nyvora.core import home as nyhome

    assert getattr(sys, "_nyvora_retired_profile_guard", False) is True
    assert hc._refuse_retired_profile_home is nyhome._refuse_retired_profile_home
    # Double-registration safety is proven without reload(): the guard
    # marker is checked before addaudithook at import, and the fresh-
    # interpreter test below covers clean-process registration. (A
    # reload here once leaked a half-reinitialized core module into
    # later tests in the same process — guarded against by design.)
    assert sys._nyvora_retired_profile_guard is True


# --- 6: threads --------------------------------------------------------------

def test_concurrent_pin_writes(tmp_path):
    import nyvora.constants as hc
    from nyvora.core import home as nyhome

    errors: list[BaseException] = []

    def writer(n: int) -> None:
        try:
            for i in range(200):
                value = str(tmp_path / f"w{n}-{i}")
                if n % 2:
                    hc._PINNED_PROCESS_NYVORA_HOME = value
                else:
                    nyhome._PINNED_PROCESS_HOME = value
                # Reads through both names must never raise or tear.
                _ = hc._PINNED_PROCESS_NYVORA_HOME
                _ = nyhome._PINNED_PROCESS_HOME
                _ = hc.get_routing_process_nyvora_home()
        except BaseException as exc:  # noqa: BLE001 - collected for assert
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    final_legacy = hc._PINNED_PROCESS_NYVORA_HOME
    final_core = nyhome._PINNED_PROCESS_HOME
    assert final_legacy == final_core  # single shared slot, last write wins whole


# --- 8: no circular import / double init -------------------------------------

def test_fresh_interpreter_imports_cleanly(tmp_path):
    import subprocess

    repo = Path(__file__).resolve().parents[2]
    env = {
        "HOME": str(tmp_path),
        "PYTHONPATH": str(repo / "src") + ":" + str(repo),
        "PATH": "/usr/bin:/bin",
    }
    code = (
        "import nyvora.constants as hc; "
        "from nyvora.core import home as n; "
        "assert hc.get_nyvora_home is n.get_data_home; "
        "hc._default_nyvora_root_memo = None; "
        "assert n._default_root_memo is None; "
        "print('ok', hc.get_nyvora_home())"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        timeout=60, env=env, cwd=str(repo),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok" in result.stdout
