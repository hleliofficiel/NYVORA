"""``nyvora.cli.chat_launch``: what a plugin's own chat launcher calls around its client process."""
import json
import os
import subprocess

import pytest

from nyvora.cli.main import PROJECT_ROOT
from tests.fixtures.child_env import nyvora_child_env


def test_exit_summary_names_the_launchers_command(tmp_path, monkeypatch, capsys):
    from nyvora.cli.chat_launch import print_exit_summary
    from persistence_assembly import open_persistence, profile_scope
    from tests.fixtures.storage_seed import seed_messages, seed_session
    home = tmp_path / '.nyvora'
    home.mkdir()
    monkeypatch.setenv('NYVORA_HOME', str(home))
    with open_persistence(profile_scope(home=home)) as db:
        seed_session(db, '20261110_120000_abc123', 'tui', title='Demo chat')
        seed_messages(db, '20261110_120000_abc123', {'role': 'user', 'content': 'q'},
                      {'role': 'assistant', 'content': 'a'})
        seed_session(db, '20261110_120001_empty0', 'tui')

    print_exit_summary('20261110_120000_abc123', command='nyvora demo')
    out = capsys.readouterr().out
    assert '  nyvora demo --resume 20261110_120000_abc123\n' in out
    assert '  nyvora demo -c "Demo chat"\n' in out
    assert '--tui' not in out

    print_exit_summary('20261110_120001_empty0', command='nyvora demo')
    assert capsys.readouterr().out == ''


def test_nyvora_command_runs_this_install_without_pythonpath(tmp_path):
    from nyvora.cli.chat_launch import nyvora_command
    home = tmp_path / '.nyvora'
    home.mkdir()
    (home / 'config.yaml').write_text('updates:\n  check: false\n', encoding='utf-8')
    env = nyvora_child_env(('PATH',), NYVORA_HOME=str(home), HOME=str(tmp_path))
    child = subprocess.run(nyvora_command(['--version']), env=env, cwd=str(tmp_path), capture_output=True,
                           text=True, timeout=60, check=False)
    assert child.returncode == 0, child.stderr
    assert child.stdout.startswith('NYVORA Agent v')
    assert f'Install directory: {PROJECT_ROOT}\n' in child.stdout


@pytest.mark.platforms('windows')  # only Windows publishes the launcher as nyvora_exe or nyvora.cmd
def test_nyvora_command_starts_with_a_file_windows_can_start(tmp_path, monkeypatch):
    from nyvora.cli import main
    from nyvora.cli.chat_launch import nyvora_command
    store = tmp_path / 'store'
    python = store / 'py' / 'python.exe'
    python.parent.mkdir(parents=True)
    python.write_bytes(b'')
    (store / 'facts.json').write_text(json.dumps({'packages': {'python': {'entry': 'py'}}}), encoding='utf-8')
    monkeypatch.setenv('NYVORA_RUNTIME_DIR', str(store))
    launchers = tmp_path / 'install' / '.nyvora' / 'bin'
    launchers.mkdir(parents=True)
    monkeypatch.setattr(main, 'PROJECT_ROOT', tmp_path / 'install')

    # Only the batch fallback is published: no child process starts it without a shell.
    (launchers / 'nyvora.cmd').write_text('@echo off\r\n', encoding='utf-8')
    command = nyvora_command(['--version'])
    assert os.path.samefile(command[0], python)
    assert command[-1] == '--version'

    (launchers / 'nyvora.exe').write_bytes(b'MZ')
    command = nyvora_command(['--version'])
    assert os.path.samefile(command[0], launchers / 'nyvora.exe')
    assert command[1:] == ['--version']
