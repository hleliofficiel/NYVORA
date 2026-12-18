"""Wave 3: the moved persistence engine must keep ONE module object
per submodule under BOTH dotted names (legacy and nyvora.), in both
import orders — tests patch these objects at scale."""

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _run(code: str) -> str:
    r = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, timeout=300, cwd=str(REPO),
    )
    assert r.returncode == 0, (r.stdout, r.stderr[-3000:])
    return r.stdout


def test_legacy_first_identity():
    out = _run(
        "import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'src')\n"
        "import persistence.sqlite._holder as h1\n"
        "from nyvora.persistence.sqlite import _holder as h2\n"
        "assert h1 is h2, 'holder identity split'\n"
        "import persistence_assembly as pa1\n"
        "from nyvora.persistence_assembly import open_persistence as op2\n"
        "assert pa1.open_persistence is op2, 'assembly identity split'\n"
        "print('LEGACY-FIRST-OK')\n"
    )
    assert "LEGACY-FIRST-OK" in out


def test_native_first_identity():
    out = _run(
        "import sys; sys.path.insert(0, 'src'); sys.path.insert(0, '.')\n"
        "from nyvora.persistence.sqlite._state import dbfile as d2\n"
        "import persistence.sqlite._state.dbfile as d1\n"
        "assert d1 is d2, 'dbfile identity split'\n"
        "print('NATIVE-FIRST-OK')\n"
    )
    assert "NATIVE-FIRST-OK" in out


def test_engine_files_live_in_native_tree():
    import persistence.sqlite._state.dbfile as legacy_dbfile

    p = Path(legacy_dbfile.__file__).resolve()
    assert (REPO / "src/nyvora/persistence").is_file() or p.is_relative_to(
        REPO / "src/nyvora/persistence"
    ), f"engine executing from legacy tree: {p}"
