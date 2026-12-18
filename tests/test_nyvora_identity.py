"""NYVORA identity transformation checks (ADR-0002).

Verifies by execution that:
- the `nyvora` bootstrap resolves NYVORA_HOME / ~/.nyvora and maps it onto
  NYVORA_HOME only when unset (explicit NYVORA_HOME always wins);
- NYVORA launches present NYVORA (parser prog/description/epilogue, banner
  label, prompt identity, default skin agent name, help guidance);
- plain `nyvora` launches keep the upstream presentation unchanged.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

import nyvora_bootstrap as nyvora


# --------------------------------------------------------------------------
# bootstrap / data-home rules
# --------------------------------------------------------------------------

def test_default_home_is_dot_nyvora(tmp_path):
    assert nyvora.resolve_nyvora_home({}, tmp_path) == tmp_path / ".nyvora"


def test_nyvora_home_env_wins(tmp_path):
    env = {"NYVORA_HOME": str(tmp_path / "custom")}
    assert nyvora.resolve_nyvora_home(env, tmp_path) == tmp_path / "custom"


def test_blank_nyvora_home_falls_back_to_default(tmp_path):
    env = {"NYVORA_HOME": "   "}
    assert nyvora.resolve_nyvora_home(env, tmp_path) == tmp_path / ".nyvora"


def test_apply_sets_nyvora_home_only_when_unset(tmp_path):
    env: dict[str, str] = {}
    home = nyvora.apply_nyvora_environment(env, tmp_path)
    assert env["NYVORA_HOME"] == str(home) == str(tmp_path / ".nyvora")
    assert env["NYVORA_LAUNCHED"] == "1"
    assert nyvora.is_nyvora_launch(env) is True


def test_explicit_nyvora_home_always_wins(tmp_path):
    env = {"NYVORA_HOME": str(tmp_path / "nyv")}
    home = nyvora.apply_nyvora_environment(env)
    assert home == tmp_path / "nyv"
    assert env["NYVORA_HOME"] == str(tmp_path / "nyv")


@pytest.mark.parametrize("value,expected", [(None, False), ("", False), ("0", False), ("1", True)])
def test_is_nyvora_launch_marker(value, expected):
    env: dict[str, str] = {}
    if value is not None:
        env["NYVORA_LAUNCHED"] = value
    assert nyvora.is_nyvora_launch(env) is expected


def test_bootstrap_creates_no_nyvora_dir(tmp_path, monkeypatch):
    """Applying the NYVORA env must not create ~/.nyvora under the fake HOME."""
    monkeypatch.setenv("HOME", str(tmp_path))
    env: dict[str, str] = {}
    nyvora.apply_nyvora_environment(env, tmp_path)
    assert not (tmp_path / ".nyvora").exists()


# --------------------------------------------------------------------------
# conditional presentation: nyvora mode (upstream) vs nyvora mode
# --------------------------------------------------------------------------

@pytest.fixture(params=[False, True], ids=["nyvora", "nyvora"])
def launch(request, monkeypatch):
    if request.param:
        monkeypatch.setenv("NYVORA_LAUNCHED", "1")
    else:
        monkeypatch.delenv("NYVORA_LAUNCHED", raising=False)
    return request.param


def test_parser_presentation(launch):
    from nyvora.cli._parser import build_top_level_parser

    parser, _subs, chat = build_top_level_parser()
    if launch:
        assert parser.prog == "nyvora"
        assert parser.description.startswith("NYVORA")
        assert "nyvora chat" in (parser.epilog or "")
        assert chat.description.lower().endswith("nyvora agent")
    else:
        assert parser.prog == "nyvora"
        assert parser.description.startswith("NYVORA")
        assert "nyvora chat" in (parser.epilog or "")
        assert chat.description.lower().endswith("nyvora agent")


def test_banner_label(launch):
    from nyvora.cli.banner import format_banner_version_label

    label = format_banner_version_label()
    if launch:
        assert label.startswith("NYVORA"), label
    else:
        assert label.startswith("NYVORA"), label


def test_default_skin_agent_name(launch):
    from nyvora.cli.skin_engine import load_skin

    name = load_skin("default").get_branding("agent_name")
    assert name == "NYVORA Agent"


def test_prompt_identity_and_guidance(launch):
    import importlib

    import agent.prompt_builder as pb

    importlib.reload(pb)
    if launch:
        assert pb.DEFAULT_AGENT_IDENTITY.lower().startswith("you are nyvora agent")
        assert "nousresearch" not in pb.NYVORA_AGENT_HELP_GUIDANCE
    else:
        assert pb.DEFAULT_AGENT_IDENTITY.lower().startswith("you are nyvora agent")
        assert "NYVORA" in pb.NYVORA_AGENT_HELP_GUIDANCE
