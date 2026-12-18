"""Before/after parity for the constants path-set migration (ADR-0003).

Every case here asserts the NYVORA core result equals the foundation
result under identical conditions, and that the legacy names in
`nyvora.constants` still resolve to the same behavior (compat shim).
These tests were written against the pre-migration implementation and
must keep passing unchanged after the flip (except where noted).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import nyvora.constants as hc
from nyvora.core import home as nyhome
from nyvora.core import platform_detect as nyplatform


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for var in ("NYVORA_HOME", "NYVORA_LAUNCHED", "NYVORA_HOME", "NYVORA_DATA_DIR_SUFFIX"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(hc, "_PINNED_PROCESS_NYVORA_HOME", None, raising=False)
    monkeypatch.setattr(hc, "_profile_fallback_warned", True, raising=False)  # silence one-shot warn
    hc._HOME_KEY_CACHE.clear()
    hc._default_nyvora_root_memo = None


def test_default_resolution_parity(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    assert nyhome.get_data_home() == hc.get_nyvora_home() == tmp_path / ".nyvora"
    assert nyhome.get_process_home() == hc.get_process_nyvora_home()
    assert nyhome.get_default_root() == hc.get_default_nyvora_root() == tmp_path / ".nyvora"
    assert nyhome.get_config_path() == tmp_path / ".nyvora" / "config.yaml"
    assert nyhome.get_env_path() == tmp_path / ".nyvora" / ".env"
    assert nyhome.get_skills_dir() == tmp_path / ".nyvora" / "skills"
    assert nyhome.home_key() == hc.nyvora_home_key()
    assert nyhome.display_home() == hc.display_nyvora_home() == "~/.nyvora"


def test_env_home_parity(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    custom = tmp_path / "custom-root"
    monkeypatch.setenv("NYVORA_HOME", str(custom))
    assert nyhome.get_data_home() == hc.get_nyvora_home() == custom
    assert nyhome.get_default_root() == hc.get_default_nyvora_root() == custom
    assert nyhome.get_config_path() == custom / "config.yaml"
    assert nyhome.home_key() == hc.nyvora_home_key()


def test_nyvora_launch_home_parity(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    import nyvora_bootstrap

    env: dict[str, str] = {}
    nyvora_bootstrap.apply_nyvora_environment(env, tmp_path)
    monkeypatch.setenv("NYVORA_HOME", env["NYVORA_HOME"])
    hc._default_nyvora_root_memo = None
    assert nyhome.get_data_home() == hc.get_nyvora_home() == tmp_path / ".nyvora"
    assert nyhome.display_home() == "~/.nyvora"
    assert not (tmp_path / ".nyvora").exists()


def test_profile_layout_parity(tmp_path):
    plain = tmp_path / "root"
    named = plain / "profiles" / "coder"
    deep = named / "sessions"
    for p in (plain, named, deep):
        assert nyhome.profile_layout_root(p) == hc.profile_layout_root(p)
        assert nyhome.profile_layout_name(p) == hc.profile_layout_name(p)
    assert nyhome.profile_layout_root(named) == plain
    # profile_layout_name names only the direct profile path (upstream:
    # `home.parent.name == "profiles"`); deeper descendants resolve via
    # named_profile_home instead. Asserted against the foundation value.
    assert nyhome.profile_layout_name(named) == hc.profile_layout_name(named) == "coder"
    assert nyhome.named_profile_home(deep) == hc.named_profile_home(deep)


def test_profile_name_and_identity(tmp_path):
    root = tmp_path / ".nyvora"
    prof = root / "profiles" / "coder"
    prof.mkdir(parents=True)
    # profile_name_for_home("default") only for the process default root;
    # an arbitrary .nyvora-shaped dir under tmp is not it (upstream rule).
    assert nyhome.profile_name_for_home(root) == hc.profile_name_for_home(root)
    assert nyhome.profile_name_for_home(prof) == hc.profile_name_for_home(prof) == "coder"
    assert nyhome.named_profile_is_live(prof) == hc.named_profile_is_live(prof) is False
    (prof / "config.yaml").write_text("x: 1\n", encoding="utf-8")
    assert nyhome.named_profile_is_live(prof) == hc.named_profile_is_live(prof) is True
    assert nyhome.named_profile_has_identity(prof) == hc.named_profile_has_identity(prof) is True
    nyhome.mark_named_profile_deleted(prof)
    assert nyhome.named_profile_is_deleted(prof) == hc.named_profile_is_deleted(prof) is True
    assert nyhome.named_profile_is_live(prof) is False
    nyhome.clear_named_profile_deleted(prof)
    assert nyhome.named_profile_is_deleted(prof) is False


def test_root_for_environment_parity(tmp_path):
    env = {"HOME": str(tmp_path), "NYVORA_HOME": str(tmp_path / "r" / "profiles" / "x")}
    assert nyhome.root_for_environment(env) == hc.nyvora_root_for_environment(env) == tmp_path / "r"
    env2 = {"HOME": str(tmp_path)}
    assert nyhome.root_for_environment(env2) == hc.nyvora_root_for_environment(env2) == tmp_path / ".nyvora"
    env3 = {"NYVORA_HOME": "relative/path"}
    assert nyhome.root_for_environment(env3) == hc.nyvora_root_for_environment(env3) is None


def test_pinned_home_parity(tmp_path, monkeypatch):
    pinned = tmp_path / "pinned-home"
    try:
        nyhome.pin_process_home(pinned)
        assert nyhome.process_home_is_pinned() == hc.process_nyvora_home_is_pinned() is True
        assert nyhome.get_routing_process_home() == hc.get_routing_process_nyvora_home() == pinned
        # Legacy write must be visible through the new API and vice versa.
        hc.pin_process_nyvora_home(None)
        assert nyhome.process_home_is_pinned() is False
        nyhome.pin_process_home(pinned)
        assert hc.process_nyvora_home_is_pinned() is True
    finally:
        nyhome.pin_process_home(None)


def test_memo_reset_via_legacy_name(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("NYVORA_HOME", str(tmp_path / "a"))
    first = nyhome.get_default_root()
    monkeypatch.setenv("NYVORA_HOME", str(tmp_path / "b"))
    # Legacy test idiom: reset the memo through the old module attribute.
    hc._default_nyvora_root_memo = None
    assert nyhome.get_default_root() == tmp_path / "b" == hc.get_default_nyvora_root()
    assert first == tmp_path / "a"


def test_dir_resolution_parity(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("NYVORA_HOME", str(tmp_path / "home"))
    assert nyhome.get_subdir("pairing-store", "pairing") == hc.get_nyvora_dir("pairing-store", "pairing")
    legacy = tmp_path / "home" / "pairing"
    legacy.mkdir(parents=True)
    # An EMPTY legacy dir does not count (upstream rule, #27602): the new
    # subpath still wins until the legacy dir is populated.
    assert nyhome.get_subdir("pairing-store", "pairing") == tmp_path / "home" / "pairing-store"
    (legacy / "state.json").write_text("{}", encoding="utf-8")
    assert nyhome.get_subdir("pairing-store", "pairing") == legacy
    assert hc.get_nyvora_dir("pairing-store", "pairing") == legacy
    assert nyhome.get_optional_skills_dir() == hc.get_optional_skills_dir()
    assert nyhome.iter_node_dirs() == hc.iter_nyvora_node_dirs()


def test_mkdir_under_home_creates(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    home = tmp_path / ".nyvora"
    target = home / "logs"
    out = nyhome.mkdir_under_home(target)
    assert out == target and target.is_dir()
    legacy = hc.mkdir_under_nyvora_home(home / "cache")
    assert legacy == home / "cache" and (home / "cache").is_dir()


def test_compat_identity():
    """Legacy names must be the very same callables as the NYVORA core."""
    pairs = [
        (hc.get_nyvora_home, nyhome.get_data_home),
        (hc.get_process_nyvora_home, nyhome.get_process_home),
        (hc.get_default_nyvora_root, nyhome.get_default_root),
        (hc.nyvora_home_key, nyhome.home_key),
        (hc.display_nyvora_home, nyhome.display_home),
        (hc.get_config_path, nyhome.get_config_path),
        (hc.get_env_path, nyhome.get_env_path),
        (hc.get_skills_dir, nyhome.get_skills_dir),
        (hc.profile_layout_root, nyhome.profile_layout_root),
        (hc.profile_layout_name, nyhome.profile_layout_name),
        (hc.named_profile_home, nyhome.named_profile_home),
        (hc.profile_name_for_home, nyhome.profile_name_for_home),
        (hc.named_profile_is_live, nyhome.named_profile_is_live),
        (hc.named_profile_has_identity, nyhome.named_profile_has_identity),
        (hc.nyvora_root_for_environment, nyhome.root_for_environment),
        (hc.pin_process_nyvora_home, nyhome.pin_process_home),
        (hc.get_routing_process_nyvora_home, nyhome.get_routing_process_home),
        (hc.process_nyvora_home_is_pinned, nyhome.process_home_is_pinned),
        (hc.mkdir_under_nyvora_home, nyhome.mkdir_under_home),
        (hc.get_nyvora_dir, nyhome.get_subdir),
        (hc.get_optional_skills_dir, nyhome.get_optional_skills_dir),
        (hc.get_bundled_skills_dir, nyhome.get_bundled_skills_dir),
        (hc.iter_nyvora_node_dirs, nyplatform.iter_node_dirs),
        (hc.find_node_executable, nyplatform.find_node_executable),
        (hc.is_container, nyplatform.is_container),
        (hc.is_wsl, nyplatform.is_wsl),
    ]
    for legacy, core in pairs:
        assert legacy is core, f"{legacy.__name__} is not the NYVORA core callable"
