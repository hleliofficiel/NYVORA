"""Parity for the nyvora.scope -> nyvora.core.scope migration (ADR-0003).

The ContextVar must remain ONE object shared by both names, classes
must be identical, and push/pop/fold semantics must match the
foundation exactly (this suite was written against HEAD behavior and
must pass before and after the compat flip).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import nyvora.scope as legacy
from nyvora.core import scope as core


def test_same_classes_and_state():
    for name in ("Principal", "System", "Group", "Fence", "Scope", "TurnScope",
                 "ScopeSwitchRefused", "BoundSecrets", "ScopeState", "StateToken",
                 "LOCAL_OWNER", "current_state", "current_scope", "push_state", "pop_state"):
        assert getattr(legacy, name) is getattr(core, name), name
    assert legacy._STATE is core._STATE
    assert legacy._EMPTY is core._EMPTY
    assert legacy.LOCAL_TENANT == core.LOCAL_TENANT == "local"


def test_push_pop_roundtrip_both_names():
    assert core.current_state() is core._EMPTY
    tok1 = legacy.push_state(home="/tmp/a")
    try:
        assert core.current_state().home == "/tmp/a"
        tok2 = core.push_state(home="/tmp/b", terminal={"x": 1})
        try:
            assert legacy.current_state().home == "/tmp/b"
            assert core.current_state().terminal == {"x": 1}
        finally:
            legacy.pop_state(tok2)
        assert core.current_state().home == "/tmp/a"
    finally:
        core.pop_state(tok1)
    assert legacy.current_state() is legacy._EMPTY


def test_out_of_order_pop_replays_later_changes():
    t1 = core.push_state(home="/one")
    t2 = core.push_state(secrets=core.BoundSecrets({"k": "v"}, None))
    legacy.pop_state(t1)  # must replay t2 onto the empty base
    try:
        state = core.current_state()
        assert state.home is None
        assert state.secrets is not None and state.secrets.mapping == {"k": "v"}
    finally:
        core.pop_state(t2)
        legacy.pop_state(t2)  # stale reset: must be a no-op


def test_context_isolation():
    import contextvars

    seen: list[object] = []

    def in_context():
        ctx = contextvars.copy_context()
        ctx.run(lambda: seen.append(core.current_scope()))
        tok = core.push_state(home="/ctx")
        try:
            ctx2 = contextvars.copy_context()
            ctx2.run(lambda: seen.append(core.current_state().home))
        finally:
            core.pop_state(tok)

    in_context()
    assert seen == [None, "/ctx"]

def test_home_override_peek_sees_core_state(tmp_path, monkeypatch):
    """nyvora.core.home reads the override via sys.modules['nyvora.scope'].

    After the flip the compat module must still be registered under that
    name with a working current_state, so get_data_home honors pushes
    made through either name.
    """
    if not (_SRC / "nyvora" / "constants.py").is_file():
        pytest.skip("requires the NYVORA constants migration batch")
    import nyvora.constants as hc

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("NYVORA_HOME", raising=False)
    tok = core.push_state(home=str(tmp_path / "scoped"))
    try:
        assert hc.get_nyvora_home() == tmp_path / "scoped"
        assert sys.modules["nyvora.scope"].current_state().home == str(tmp_path / "scoped")
    finally:
        core.pop_state(tok)
