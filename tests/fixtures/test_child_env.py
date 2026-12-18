"""nyvora_child_env: a rebuilt child env always keeps the suite's opt-outs."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.fixtures.child_env import nyvora_child_env, prebuilt_tui_env

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_a_scrubbed_child_still_runs_with_lazy_installs_off(monkeypatch, tmp_path):
    monkeypatch.setenv("NYVORA_DISABLE_LAZY_INSTALLS", "1")
    env = nyvora_child_env(lambda k: not k.startswith("NYVORA_"), NYVORA_HOME=str(tmp_path))
    probe = ("import os, json; print(json.dumps([os.environ.get(k) for k in "
             "('NYVORA_DISABLE_LAZY_INSTALLS', 'NYVORA_HOME')]))")
    out = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True,
                         timeout=60, check=True).stdout
    assert json.loads(out) == ["1", str(tmp_path)]


def test_outside_the_suite_the_opt_out_still_holds(monkeypatch):
    monkeypatch.delenv("NYVORA_DISABLE_LAZY_INSTALLS", raising=False)
    env = nyvora_child_env(("PATH",), HOME="/nonexistent")
    assert env["NYVORA_DISABLE_LAZY_INSTALLS"] == "1"
    assert env["HOME"] == "/nonexistent"


def test_prebuilt_tui_env_resolves_node_with_lazy_installs_off(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not on PATH")
    home = tmp_path / "home"
    nyvora_home = home / ".nyvora"
    tui_dir = tmp_path / "tui"
    entry = tui_dir / "dist" / "entry.js"
    entry.parent.mkdir(parents=True)
    entry.write_text("", encoding="utf-8")

    env = nyvora_child_env(
        lambda k: not k.startswith("NYVORA_"),
        HOME=str(home),
        NYVORA_HOME=str(nyvora_home),
        PYTHONPATH=str(REPO_ROOT),
        **prebuilt_tui_env(tui_dir),
    )
    probe = (
        "import json, sys; from pathlib import Path; "
        "from nyvora.cli.main_tui_launch import _make_tui_argv; "
        "argv, cwd = _make_tui_argv(Path(sys.argv[1]), tui_dev=False); "
        "print(json.dumps({'argv': argv, 'cwd': str(cwd)}))"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe, str(tmp_path / "missing-ui-tui")],
        env=env, capture_output=True, text=True, timeout=60, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"argv": [node, "--expose-gc", str(entry)], "cwd": str(tui_dir)}
    assert not (nyvora_home / "tools").exists()


def test_prebuilt_tui_env_omits_nyvora_node_when_node_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert prebuilt_tui_env(tmp_path / "tui") == {"NYVORA_TUI_DIR": str(tmp_path / "tui")}
