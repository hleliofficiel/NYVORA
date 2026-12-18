"""Parity tests for the NYVORA core path API (ADR-0003 phase 1).

`nyvora.core.constants` must resolve exactly like the foundation
resolver in every mode: NYVORA launch, plain nyvora launch, explicit
NYVORA_HOME, and context-local profile override.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Scaffold import path: src/ layout is not packaged yet (ADR-0003 wiring
# comes with the first real migration). tests/conftest.py puts the repo
# root on sys.path; add src/ the same way so collection works today.
_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import nyvora.constants as foundation
from nyvora.core import constants as nyvora_core


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for var in ("NYVORA_HOME", "NYVORA_LAUNCHED", "NYVORA_HOME"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(foundation, "_PINNED_PROCESS_NYVORA_HOME", None)


def test_nyvora_mode_matches_foundation():
    assert nyvora_core.get_data_home() == foundation.get_nyvora_home()
    assert nyvora_core.get_process_home() == foundation.get_process_nyvora_home()
    assert nyvora_core.get_config_path() == foundation.get_nyvora_home() / "config.yaml"
    assert nyvora_core.get_env_path() == foundation.get_nyvora_home() / ".env"
    assert nyvora_core.home_key() == foundation.nyvora_home_key()
    assert nyvora_core.display_home() == foundation.display_nyvora_home()


def test_nyvora_launch_home_under_fake_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    import nyvora_bootstrap

    env: dict[str, str] = {}
    nyvora_bootstrap.apply_nyvora_environment(env, tmp_path)
    monkeypatch.setenv("NYVORA_HOME", env["NYVORA_HOME"])
    assert nyvora_core.get_data_home() == tmp_path / ".nyvora"
    assert nyvora_core.get_config_path() == tmp_path / ".nyvora" / "config.yaml"
    assert nyvora_core.display_home() == "~/.nyvora"
    assert not (tmp_path / ".nyvora").exists()


def test_explicit_nyvora_home_wins(tmp_path, monkeypatch):
    # Pure mapping semantics (no process env): an explicit NYVORA_HOME in the
    # target mapping is never overwritten, and NYVORA_HOME in the same
    # mapping is what gets resolved. The process-level behavior (conftest
    # sandbox, pinned homes) is covered by the live-launch checks instead.
    import nyvora_bootstrap

    env = {"NYVORA_HOME": str(tmp_path / "nyv")}
    home = nyvora_bootstrap.apply_nyvora_environment(env, tmp_path)
    assert home == tmp_path / "nyv"
    assert env["NYVORA_HOME"] == str(tmp_path / "nyv")  # never overwritten
    assert env["NYVORA_LAUNCHED"] == "1"
