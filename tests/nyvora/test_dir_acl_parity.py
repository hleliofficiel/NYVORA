"""Parity for the nyvora.dir_acl -> nyvora.core.dir_acl migration (ADR-0003).

Same callables, same _granted set object, same patch semantics: tests
that patch `nyvora.dir_acl.grant_user_access` /
`process_is_elevated` / `_grant_with_pywin32` must steer the core's
`make_user_dir` exactly as before the move.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import nyvora.dir_acl as legacy
from nyvora.core import dir_acl as core


def test_same_callables_and_state():
    for name in ("make_user_dir", "repair_user_dir", "grant_user_access",
                 "grant_tree_user_access", "process_is_elevated",
                 "process_elevation", "process_elevation_type",
                 "is_reparse_point", "unusable_dir_remedy",
                 "iter_tree_without_reparse_points", "ReparsePointRefused"):
        assert getattr(legacy, name) is getattr(core, name), name
    assert legacy._granted is core._granted


def test_make_user_dir_creates(tmp_path):
    target = tmp_path / "a" / "b"
    out = core.make_user_dir(target, parents=True, exist_ok=True)
    assert out == target and target.is_dir()
    legacy_target = tmp_path / "c"
    assert legacy.make_user_dir(legacy_target, parents=True, exist_ok=True) == legacy_target
    assert legacy_target.is_dir()


def test_legacy_patch_steers_core(monkeypatch, tmp_path):
    granted: list[Path] = []
    monkeypatch.setattr(legacy, "process_is_elevated", lambda: True)
    monkeypatch.setattr(legacy, "grant_user_access", lambda p, **_k: granted.append(p) or True)
    monkeypatch.setattr(legacy, "_granted", set())
    out = core.make_user_dir(tmp_path / "steered", parents=True, exist_ok=True)
    assert out == tmp_path / "steered"
    assert granted == [tmp_path / "steered"]


def test_granted_set_shared(tmp_path, monkeypatch):
    monkeypatch.setattr(legacy, "process_is_elevated", lambda: True)
    granted: list[Path] = []
    monkeypatch.setattr(legacy, "grant_user_access", lambda p, **_k: granted.append(p) or True)
    # Same set object on both names, and the core's make_user_dir is
    # steered by the legacy patch (compat seam): exactly one grant.
    assert legacy._granted is core._granted
    legacy._granted.clear()
    core.make_user_dir(tmp_path / "once", parents=True, exist_ok=True)
    core.make_user_dir(tmp_path / "once", parents=True, exist_ok=True)
    assert granted.count(tmp_path / "once") == 1
