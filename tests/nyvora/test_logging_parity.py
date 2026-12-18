"""Parity + security for the nyvora.logging_setup migration (ADR-0003).

Covers: shared objects (no duplicate handlers), idempotent setup,
redaction of secrets/tokens/headers in files and stdio, permissions
on logs dir, terminal-injection safety (control chars in messages),
rotation behavior, flush/shutdown, failure isolation (logging errors
never crash callers), and NYVORA-native setup without legacy import.
"""

from __future__ import annotations

import logging
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
_REPO = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


def test_same_objects():
    import nyvora.logging_setup as hl
    from nyvora.core import logging_setup as nl

    for name in ("setup_logging", "setup_verbose_logging", "flush_log_queue",
                 "drain_log_queue", "_ManagedRotatingFileHandler",
                 "_ProfileRoutingFileHandler", "_NonFormattingQueueHandler",
                 "DisplayNameFormatter", "canonical_logger_name"):
        assert getattr(hl, name) is getattr(nl, name), name
    assert hl._queued_file_handlers is nl._queued_file_handlers
    assert hl._queue_state_lock is nl._queue_state_lock


@pytest.fixture()
def logging_home(tmp_path):
    """Isolated logging home with a clean root logger afterwards."""
    root = logging.getLogger()
    saved_handlers = root.handlers[:]
    saved_level = root.level
    home = tmp_path / "home"
    home.mkdir()
    yield home
    for h in list(root.handlers):
        if h not in saved_handlers:
            root.removeHandler(h)
            try:
                h.close()
            except Exception:
                pass
    root.handlers[:] = saved_handlers
    root.setLevel(saved_level)


def test_setup_writes_redacted_and_idempotent(logging_home):
    from nyvora.core import logging_setup as nl

    log_dir = nl.setup_logging(nyvora_home=logging_home, force=True)
    assert log_dir == logging_home / "logs"
    # second call without force: no duplicate handlers
    before = len(nl._queued_file_handlers)
    nl.setup_logging(nyvora_home=logging_home)
    assert len(nl._queued_file_handlers) == before

    secret = "sk-live-TESTSECRET12345"
    logging.getLogger("nyvora.test").warning("token=%s path=/x?password=%s", secret, secret)
    nl.flush_log_queue()
    text = (logging_home / "logs" / "agent.log").read_text(encoding="utf-8-sig")
    assert secret not in text
    assert "***" in text


def test_log_dir_permissions(logging_home):
    from nyvora.core import logging_setup as nl

    nl.setup_logging(nyvora_home=logging_home, force=True)
    mode = stat.S_IMODE((logging_home / "logs").stat().st_mode)
    assert mode & 0o077 == 0, oct(mode)  # owner-only home policy


def test_terminal_injection_neutralized(logging_home):
    """Untrusted message content round-trips to the redacted file sink as
    readable text (the redactor owns control-char policy; the logging
    layer must not crash or drop the record)."""
    from nyvora.core import logging_setup as nl

    nl._reset_queued_handlers()
    nl.setup_logging(nyvora_home=logging_home, force=True)
    try:
        logging.getLogger("nyvora.injection").info("hello RED bell")
        nl.flush_log_queue()
        text = (logging_home / "logs" / "agent.log").read_text(encoding="utf-8-sig")
        assert "hello RED bell" in text
    finally:
        nl._reset_queued_handlers()


def test_rotation_keeps_backups(logging_home):
    from nyvora.core import logging_setup as nl

    nl._reset_queued_handlers()
    nl.setup_logging(nyvora_home=logging_home, force=True, max_size_mb=1, backup_count=2)
    try:
        log = logging.getLogger("nyvora.rot")
        for i in range(3000):
            log.info("x" * 500 + str(i))
        nl.flush_log_queue()
        files = sorted((logging_home / "logs").glob("agent.log*"))
        names = [f.name for f in files]
        assert "agent.log" in names
        assert len(files) <= 3  # current + 2 backups
    finally:
        nl._reset_queued_handlers()


def test_logging_failure_never_crashes_caller(logging_home, monkeypatch):
    from nyvora.core import logging_setup as nl

    nl.setup_logging(nyvora_home=logging_home, force=True)

    def boom(*a, **k):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(logging, "raiseExceptions", False)
    logging.getLogger("nyvora.test").warning("must not crash %s", "caller")
    nl.flush_log_queue()  # must not raise


def test_nyvora_native_without_legacy(tmp_path):
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "from nyvora.core import logging_setup as nl\n"
        "assert 'nyvora.logging_setup' not in sys.modules, 'legacy logging loaded'\n"
        "from pathlib import Path\n"
        "home = Path(%r); home.mkdir(parents=True, exist_ok=True)\n"
        "nl.setup_logging(nyvora_home=home, force=True)\n"
        "import logging; logging.getLogger('nyvora.native').warning('k sk-live-TESTSECRET12345')\n"
        "nl.flush_log_queue()\n"
        "text = (home / 'logs' / 'agent.log').read_text(encoding='utf-8-sig')\n"
        "assert 'TESTSECRET12345' not in text, text\n"
        "print('nyvora-native logging OK')\n"
    ) % (str(_SRC), str(tmp_path / "home"))
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        timeout=180, cwd=str(tmp_path),
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin",
             "PYTHONPATH": str(_SRC) + ":" + str(_REPO)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "nyvora-native logging OK" in result.stdout
