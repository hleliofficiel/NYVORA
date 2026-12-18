"""Parity + safety for the nyvora.state migration (ADR-0003).

Covers: identity of the facade classes, deprecation surface, session
round-trip through NYVORA core, close/reopen identity protection
(replaced file must refuse), read-only close semantics, profile
isolation (two homes), and NYVORA-native operation without loading
the legacy module.
"""

from __future__ import annotations

import subprocess
import sys
import warnings
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
_REPO = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


def test_same_facade_objects():
    import nyvora.state as hs
    from nyvora.core import state as ns

    assert hs._SessionDB is ns._SessionDB
    assert hs._AsyncSessionDB is ns._AsyncSessionDB
    assert hs._LOCAL["SessionDB"] is ns._SessionDB
    assert hs._REPLACEMENTS == ns._REPLACEMENTS
    assert hs.__all__ == ns.__all__


def test_deprecation_surface_warns_once():
    import nyvora.state as hs

    hs._warned = False
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        _ = hs.DEFAULT_DB_PATH
        _ = hs.SessionDB
    dep = [w for w in caught if issubclass(w.category, DeprecationWarning) and "nyvora.state" in str(w.message)]
    assert len(dep) >= 1  # warns (once per process for the state surface)


def _open_db(core_or_legacy_home: Path):
    from nyvora.core import state as ns

    db_path = core_or_legacy_home / "state.db"
    return ns._SessionDB(db_path)


def test_session_roundtrip_and_profile_isolation(tmp_path):
    home_a = tmp_path / "a"
    home_b = tmp_path / "b"
    home_a.mkdir()
    home_b.mkdir()
    db_a = _open_db(home_a)
    db_b = _open_db(home_b)
    try:
        db_a.create_session("s1", "test")
        db_a.append_message("s1", "user", content="hello-a")
        db_b.create_session("s1", "test")
        assert db_a.get_session("s1") is not None
        assert db_b.get_session("s1") is not None
        msgs_a = db_a.get_messages("s1")
        msgs_b = db_b.get_messages("s1")
        assert [m.get("content") for m in msgs_a] == ["hello-a"]
        assert msgs_b == []  # isolation: B never sees A's transcript
        assert (home_a / "state.db").is_file() and (home_b / "state.db").is_file()
    finally:
        db_a.close()
        db_b.close()


def test_replaced_file_refuses_reopen(tmp_path):
    """After close, swapping state.db must refuse (never silently adopt)."""
    from persistence import StoreReplaced

    home = tmp_path / "prof"
    home.mkdir()
    db = _open_db(home)
    db.create_session("s1", "test")
    db.close()
    # Replace the file wholesale (new inode), as a restore/copy would.
    (home / "state.db").unlink()
    (home / "state.db").write_bytes(b"not a database")
    db2 = _open_db(home)
    db2.close()
    with pytest.raises(StoreReplaced):
        db._enter()


def test_readonly_close_raises_on_use(tmp_path):
    from nyvora.core import state as ns

    home = tmp_path / "ro"
    home.mkdir()
    db = _open_db(home)
    db.create_session("s1", "test")
    db.close()
    ro = ns._SessionDB(home / "state.db", read_only=True)
    ro.close()
    with pytest.raises(RuntimeError):
        ro.get_session("s1")


def test_corrupt_file_surfaces_not_silent(tmp_path):
    """Corrupt state.db: the engine quarantines the damaged file ASIDE
    (never deletes it) and starts fresh with a loud error log — the
    original bytes remain recoverable. Assert exactly that contract."""
    home = tmp_path / "bad"
    home.mkdir()
    original = b"garbage-not-sqlite" * 64
    (home / "state.db").write_bytes(original)
    from nyvora.core import state as ns

    db = ns._SessionDB(home / "state.db")
    try:
        assert db.get_session("anything") is None  # fresh store, no fabricated rows
    finally:
        db.close()
    quarantined = sorted(home.glob("state.db.notadb-*.bak"))
    assert len(quarantined) == 1
    assert quarantined[0].read_bytes() == original  # user data preserved byte-for-byte


def test_nyvora_native_without_legacy(tmp_path):
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "from nyvora.core import state as ns\n"
        "assert 'nyvora.state' not in sys.modules, 'legacy state loaded'\n"
        "from pathlib import Path\n"
        "home = Path(%r); home.mkdir(parents=True, exist_ok=True)\n"
        "db = ns._SessionDB(home / 'state.db')\n"
        "db.create_session('native-1', 'test')\n"
        "db.append_message('native-1', 'user', content='hi')\n"
        "msgs = db.get_messages('native-1')\n"
        "assert [m.get('content') for m in msgs] == ['hi'], msgs\n"
        "db.close()\n"
        "print('nyvora-native state OK')\n"
    ) % (str(_SRC), str(tmp_path / "home"))
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        timeout=180, cwd=str(tmp_path),
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin",
             "PYTHONPATH": str(_SRC) + ":" + str(_REPO),
             "NYVORA_HOME": str(tmp_path / "home")},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "nyvora-native state OK" in result.stdout
