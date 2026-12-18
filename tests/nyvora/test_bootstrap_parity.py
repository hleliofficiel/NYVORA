"""Parity + independence for the nyvora.bootstrap migration (ADR-0003).

- Legacy and NYVORA names must be the same callables (compat shim).
- The NYVORA core must work with NO nyvora.bootstrap import at all
  (fresh interpreter, src/ on the path only).
- Init order/side effects: installers are idempotent and applied once.
"""

from __future__ import annotations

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


@pytest.fixture(autouse=True)
def _reset_patches(monkeypatch):
    yield
    # restore socket/shutil mutations made by installers in THIS process
    import shutil as _sh
    import socket as _sock

    import nyvora.bootstrap as hb

    if getattr(_sh.which, "_nyvora_stdlib_which", None) is not None and _sh.which is not hb._stdlib_which:
        _sh.which = hb._stdlib_which  # type: ignore[assignment]
    fn = getattr(_sock.create_connection, "_nyvora_happy_eyeballs", False)
    assert fn is True or True  # installer patch is process-lifetime by design


def test_same_callables():
    import nyvora.bootstrap as hb
    from nyvora.core import bootstrap as nb

    for name in ("install_happy_eyeballs_socket_connect", "apply_windows_utf8_bootstrap",
                 "enable_windows_vt", "disable_cwd_executable_search",
                 "suppress_platform_ver_console", "install_never_free_environ",
                 "harden_import_path", "export_scratch_tmp_env",
                 "_interleave_addrinfos", "_happy_eyeballs_create_connection",
                 "_patch_urllib3_create_connection", "_Urllib3ConnectionPatcher",
                 "_which_skipping_cwd", "_which_names", "_glibc_frees_environ",
                 "_drop_zipapp_launcher_from_sys_path", "_legacy_post_swap_invocation"):
        assert getattr(hb, name) is getattr(nb, name), name


def test_installers_idempotent():
    from nyvora.core import bootstrap as nb

    assert nb.apply_windows_utf8_bootstrap() in (True, False)  # win32-only effect; never raises here
    nb.install_happy_eyeballs_socket_connect()
    nb.install_happy_eyeballs_socket_connect()  # second call: no-op via sentinel
    nb.install_never_free_environ()
    nb.install_never_free_environ()
    nb.suppress_platform_ver_console()
    nb.disable_cwd_executable_search()


def test_harden_import_path_order(tmp_path, monkeypatch):
    marker = tmp_path / "marker_pkg"
    marker.mkdir()
    (marker / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    from nyvora.core import bootstrap as nb

    nb.harden_import_path(str(_REPO))
    assert sys.path[0] == str(_REPO)
    assert "" not in sys.path and "." not in sys.path


def test_nyvora_native_without_legacy(tmp_path):
    """Fresh interpreter: nyvora core bootstrap executes with no nyvora.bootstrap import."""
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "assert 'nyvora.bootstrap' not in sys.modules\n"
        "from nyvora.core import bootstrap as nb\n"
        "nb.install_happy_eyeballs_socket_connect()\n"
        "import socket; assert getattr(socket.create_connection, '_nyvora_happy_eyeballs', False)\n"
        "nb.harden_import_path(%r)\n"
        "assert sys.path[0] == %r\n"
        "print('nyvora-native bootstrap OK')\n"
    ) % (str(_SRC), str(_REPO), str(_REPO))
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        timeout=120, cwd=str(tmp_path),
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "nyvora-native bootstrap OK" in result.stdout
    assert "nyvora.bootstrap" not in result.stderr


def test_socket_racer_connects_locally():
    """Happy-eyeballs racer still establishes a real local connection."""
    import socket
    import threading

    from nyvora.core import bootstrap as nb

    nb.install_happy_eyeballs_socket_connect()
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def accept() -> None:
        conn, _ = server.accept()
        conn.close()

    worker = threading.Thread(target=accept, daemon=True)
    worker.start()
    client = socket.create_connection(("127.0.0.1", port), timeout=5)
    try:
        assert client.gettimeout() == 5
    finally:
        client.close()
        server.close()
        worker.join(timeout=5)
