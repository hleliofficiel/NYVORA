"""Wave 3 identity hardening — permanent regression suite (A–I).

The canonical Finder/Loader must guarantee: one module object and
one initial execution per logical module across both dotted names
(``persistence.…`` / ``nyvora.persistence.…`` plus the five top-level
companions), under concurrent first imports, cross-name circular
imports, reload, and failed initialization — with NO audit hook and
NO waiting inside the import machinery (waiting deadlocks against
CPython's per-name import locks; see
.nyvora/reports/PERSISTENCE_MODULE_IDENTITY.md).

All concurrency scenarios run in FRESH SUBPROCESSES with timeouts.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable

PREAMBLE = "import sys; sys.path.insert(0, '.'); sys.path.insert(0, 'src')\n"

TOP_LEVEL = (
    "persistence_assembly",
    "sqlite_support",
    "storage_errors",
    "storage_limits",
    "storage_user_copy",
)
DEEP = (
    "persistence.sqlite._state.dbfile",
    "persistence.sqlite.conversation._store.sessions",
    "persistence.core.errors",
)


def _run(code: str, timeout: int = 180) -> tuple[int, str, str]:
    r = subprocess.run(
        [PY, "-c", code],
        capture_output=True, text=True, timeout=timeout, cwd=str(REPO),
    )
    return r.returncode, r.stdout, r.stderr


# ---------------------------------------------------------------- A
def test_a_deadlock_regression_cross_name_cycle():
    """The confirmed deadlock scenario: thread A executes the canonical
    module whose body imports the alias name, while thread B is the
    first importer of the alias name. Must complete (no waiting in
    find_spec) with a single shared object."""
    code = PREAMBLE + (
        "import threading\n"
        "res = {}\n"
        "def imp(k, name):\n"
        "    try:\n"
        "        m = __import__(name, fromlist=['x'])\n"
        "        res[k] = ('ok', id(m))\n"
        "    except BaseException as e:\n"
        "        res[k] = ('err', repr(e))\n"
        "bar = threading.Barrier(3)\n"
        "def imp2(k, name):\n"
        "    bar.wait()\n"
        "    imp(k, name)\n"
        "ta = threading.Thread(target=imp2, args=('A', 'persistence.sqlite._state.dbfile'), daemon=True)\n"
        "tb = threading.Thread(target=imp2, args=('B', 'nyvora.persistence.sqlite._state.dbfile'), daemon=True)\n"
        "ta.start(); tb.start(); bar.wait()\n"
        "ta.join(timeout=30); tb.join(timeout=30)\n"
        "assert not ta.is_alive() and not tb.is_alive(), ('DEADLOCK', res)\n"
        "assert res['A'][0] == 'ok' and res['B'][0] == 'ok', res\n"
        "assert res['A'][1] == res['B'][1], ('split identity', res)\n"
        "print('A-DEADLOCK-REGRESSION-OK')\n"
    )
    rc, out, err = _run(code, timeout=120)
    assert rc == 0, (out, err[-3000:])
    assert "A-DEADLOCK-REGRESSION-OK" in out


# ---------------------------------------------------------------- B
@pytest.mark.parametrize("round_no", [0, 1, 2])
def test_b_concurrent_stress_100_threads_deep_modules(round_no):
    """100 threads (50/50 names) released simultaneously over deep
    modules: exactly one object, exactly one execution."""
    code = PREAMBLE + (
        "import threading\n"
        f"MODS = {DEEP!r}\n"
        "results = []\n"
        "def imp(name, bar):\n"
        "    try:\n"
        "        bar.wait(timeout=30)\n"
        "        m = __import__(name, fromlist=['x'])\n"
        "        results.append((name.split('.')[-1], id(m)))\n"
        "    except BaseException as e:\n"
        "        results.append(('ERR', repr(e)))\n"
        "threads = []\n"
        "for mod in MODS:\n"
        "    bar = threading.Barrier(51)\n"
        "    alias = 'nyvora.' + mod\n"
        "    for i in range(50):\n"
        "        nm = mod if i % 2 == 0 else alias\n"
        "        threads.append(threading.Thread(target=imp, args=(nm, bar), daemon=True))\n"
        "    [t.start() for t in threads[-50:]]\n"
        "    bar.wait(timeout=30)\n"
        "[t.join(timeout=60) for t in threads]\n"
        "alive = sum(t.is_alive() for t in threads)\n"
        "errs = [r for r in results if r[0] == 'ERR']\n"
        "assert alive == 0, f'deadlock: {alive} threads alive'\n"
        "assert not errs, errs[:3]\n"
        "assert len(results) == 150, len(results)\n"
        "by_mod = {}\n"
        "for mod, mid in results: by_mod.setdefault(mod, set()).add(mid)\n"
        "assert len(by_mod) == 3 and all(len(v) == 1 for v in by_mod.values()), by_mod\n"
        "print('B-STRESS-OK')\n"
    )
    rc, out, err = _run(code, timeout=240)
    assert rc == 0, (out, err[-3000:])
    assert "B-STRESS-OK" in out


def test_b_concurrent_stress_top_level_twins():
    """Same guarantee for the five top-level companion modules."""
    code = PREAMBLE + (
        "import threading\n"
        f"MODS = {TOP_LEVEL!r}\n"
        "bar = threading.Barrier(101)\n"
        "results = {}\n"
        "def imp(mod, name):\n"
        "    try:\n"
        "        bar.wait(timeout=30)\n"
        "        m = __import__(name, fromlist=['x'])\n"
        "        results.setdefault(mod, set()).add(id(m))\n"
        "    except BaseException as e:\n"
        "        results.setdefault(mod, set()).add(('ERR', repr(e)))\n"
        "threads = []\n"
        "for mod in MODS:\n"
        "    for i in range(20):\n"
        "        nm = mod if i % 2 == 0 else 'nyvora.' + mod\n"
        "        threads.append(threading.Thread(target=imp, args=(mod, nm), daemon=True))\n"
        "[t.start() for t in threads]\n"
        "bar.wait(timeout=30)\n"
        "[t.join(timeout=60) for t in threads]\n"
        "alive = sum(t.is_alive() for t in threads)\n"
        "bad = {k: v for k, v in results.items() if len(v) != 1 or not all(isinstance(mid, int) for mid in v)}\n"
        "assert alive == 0, f'deadlock: {alive} alive'\n"
        "assert not bad, bad\n"
        "print('B-TOPLEVEL-OK')\n"
    )
    rc, out, err = _run(code, timeout=240)
    assert rc == 0, (out, err[-3000:])
    assert "B-TOPLEVEL-OK" in out


# ---------------------------------------------------------------- C
def test_c_identity_classes_and_mutable_state_shared():
    code = PREAMBLE + (
        "import persistence.core.errors as e1\n"
        "import nyvora.persistence.core.errors as e2\n"
        "assert e1 is e2\n"
        "assert e1.PersistenceError is e2.PersistenceError\n"
        "e1._NYVORA_IDENTITY_PROBE = {'x': 1}\n"
        "assert e2._NYVORA_IDENTITY_PROBE is e1._NYVORA_IDENTITY_PROBE\n"
        "assert sys.modules['persistence.core.errors'] is e1\n"
        "assert sys.modules['nyvora.persistence.core.errors'] is e1\n"
        "print('C-IDENTITY-OK')\n"
    )
    rc, out, err = _run(code)
    assert rc == 0, (out, err[-3000:])
    assert "C-IDENTITY-OK" in out


@pytest.mark.parametrize('round_no', range(5))
def test_bci_cold_mixed_consumers(round_no):
    names = ('persistence', *TOP_LEVEL, *DEEP)
    code = PREAMBLE + f'names = {names!r}\n' + r'''
import importlib, threading, time
from concurrent.futures import ThreadPoolExecutor
from importlib.machinery import SourceFileLoader
calls = []
original = SourceFileLoader.exec_module
def traced(loader, module):
    if module.__name__ in names and '/src/nyvora/' in loader.path:
        calls.append(module.__name__)
        time.sleep(.025)
    return original(loader, module)
SourceFileLoader.exec_module = traced
barrier = threading.Barrier(180, timeout=15)
def consume(i):
    name = names[i // 20]
    barrier.wait()
    m = importlib.import_module(('nyvora.' if i % 2 else '') + name)
    if name == 'persistence_assembly':
        assert m.store_schema_version() == 35
        from persistence import ProfileScope, StorageHealth
        assert m.ProfileScope is ProfileScope and m.StorageHealth is StorageHealth
    if name == 'persistence':
        assert m.ProfileScope and m.StorageHealth
    return name, m
with ThreadPoolExecutor(180) as pool:
    results = list(pool.map(consume, range(180)))
for name, module in results:
    assert module is sys.modules[name] is sys.modules['nyvora.' + name]
assert sorted(calls) == sorted(names), calls
'''
    rc, out, err = _run(code, timeout=35)
    assert not rc, err


def test_e_contended_self_alias():
    code = PREAMBLE + r'''
import persistence, nyvora.persistence, tempfile, threading, importlib, pathlib
from concurrent.futures import ThreadPoolExecutor
persistence.started = threading.Event()
persistence.contended = threading.Event()
with tempfile.TemporaryDirectory() as td:
    persistence.__path__.insert(0, td)
    pathlib.Path(td, '_cycle.py').write_text(
        'import persistence, importlib, sys, time\n'
        'persistence.started.set()\n'
        'assert persistence.contended.wait(5)\n'
        'time.sleep(.05)\n'
        'SELF = importlib.import_module("nyvora.persistence._cycle")\n'
        'assert SELF is sys.modules[__name__], SELF\n')
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(importlib.import_module, 'persistence._cycle')
        assert persistence.started.wait(5)
        second = pool.submit(importlib.import_module, 'nyvora.persistence._cycle')
        persistence.contended.set()
        assert first.result(5) is second.result(5)
'''
    rc, out, err = _run(code, timeout=15)
    assert not rc, err


def test_d_reload_both_paths_same_object():
    code = PREAMBLE + (
        "import importlib\n"
        "import persistence.sqlite._state.dbfile as d1\n"
        "import nyvora.persistence.sqlite._state.dbfile as d2\n"
        "assert d1 is d2\n"
        "r1 = importlib.reload(d1)\n"
        "assert r1 is d1 and sys.modules['nyvora.persistence.sqlite._state.dbfile'] is r1\n"
        "r2 = importlib.reload(d2)\n"
        "assert r2 is d1\n"
        "assert sys.modules['persistence.sqlite._state.dbfile'] is r2\n"
        "print('D-RELOAD-OK')\n"
    )
    rc, out, err = _run(code)
    assert rc == 0, (out, err[-3000:])
    assert "D-RELOAD-OK" in out


# ---------------------------------------------------------------- E
def test_e_circular_cross_name_real_consumers():
    """Cross-name circularity through real facade code paths: state
    facade imports persistence lazily by legacy names while tests
    import by native names concurrently — must not deadlock or split."""
    code = PREAMBLE + (
        "import threading\n"
        "res = {}\n"
        "def w(k, fn):\n"
        "    try: res[k] = ('ok', fn())\n"
        "    except BaseException as e: res[k] = ('err', repr(e))\n"
        "def via_legacy():\n"
        "    import persistence_assembly as pa\n"
        "    return pa.store_schema_version()\n"
        "def via_native():\n"
        "    import nyvora.persistence_assembly as pa\n"
        "    return pa.store_schema_version()\n"
        "ta = threading.Thread(target=w, args=('L', via_legacy), daemon=True)\n"
        "tb = threading.Thread(target=w, args=('N', via_native), daemon=True)\n"
        "ta.start(); tb.start(); ta.join(timeout=30); tb.join(timeout=30)\n"
        "assert not ta.is_alive() and not tb.is_alive(), res\n"
        "assert res['L'] == ('ok', 35) and res['N'] == ('ok', 35), res\n"
        "import sys as _s\n"
        "assert _s.modules['persistence_assembly'] is _s.modules['nyvora.persistence_assembly']\n"
        "print('E-CIRCULAR-OK')\n"
    )
    rc, out, err = _run(code, timeout=120)
    assert rc == 0, (out, err[-3000:])
    assert "E-CIRCULAR-OK" in out


# ---------------------------------------------------------------- F
def test_f_failed_import_cleans_registry_and_retries():
    """A module whose execution raises must not stay registered as
    initialized; a subsequent import must retry cleanly (and succeed
    once the cause is gone). Uses a synthetic module via the real
    finder path (canonical name under persistence.*)."""
    code = PREAMBLE + (
        "import sys, importlib.util, pathlib, tempfile\n"
        "import persistence  # install finder + registry\n"
        "tmp = tempfile.TemporaryDirectory(); pkg = pathlib.Path(tmp.name); persistence.__path__.insert(0, tmp.name)\n"
        "bad = pkg / '_w3_failprobe.py'\n"
        "try:\n"
        "    bad.write_text('raise RuntimeError(\"boom\")\\n')\n"
        "    try:\n"
        "        __import__('nyvora.persistence._w3_failprobe')\n"
        "        raise AssertionError('expected failure')\n"
        "    except RuntimeError:\n"
        "        pass\n"
        "    assert '_w3_failprobe' not in str(sys.modules.get('persistence._w3_failprobe')) or sys.modules.get('persistence._w3_failprobe') is None\n"
        "    bad.write_text('MARK = 42\\n')\n"
        "    m = __import__('persistence._w3_failprobe', fromlist=['MARK'])\n"
        "    assert m.MARK == 42\n"
        "    m2 = __import__('nyvora.persistence._w3_failprobe', fromlist=['MARK'])\n"
        "    assert m2 is m\n"
        "    print('F-FAILURE-RETRY-OK')\n"
        "finally:\n"
        "    tmp.cleanup()\n"
        "    sys.modules.pop('persistence._w3_failprobe', None)\n"
        "    sys.modules.pop('nyvora.persistence._w3_failprobe', None)\n"
        "    import importlib; importlib.invalidate_caches()\n"
    )
    rc, out, err = _run(code)
    assert rc == 0, (out, err[-3000:])
    assert "F-FAILURE-RETRY-OK" in out
    # ensure no probe file leaked into the tree
    assert not (REPO / "src/nyvora/persistence/_w3_failprobe.py").exists()


# ---------------------------------------------------------------- G
def test_g_no_audit_hook_installed_by_mechanism():
    """The identity mechanism must not use sys.addaudithook. Detection
    is scoped to OUR shim files: poison addaudithook, then import the
    persistence package + assembly + a deep module. (Unrelated
    pre-existing Wave-2 code in nyvora.core.home legitimately installs
    its own retired-profile guard hook — that is not this mechanism,
    so the poison records the CALLER file instead of failing blindly.)
    """
    code = PREAMBLE + (
        "import traceback\n"
        "_orig = sys.addaudithook\n"
        "_calls = []\n"
        "def _trap(hook):\n"
        "    _calls.append(''.join(traceback.format_stack(limit=6)))\n"
        "    return _orig(hook)\n"
        "sys.addaudithook = _trap\n"
        "import persistence_assembly as pa\n"
        "import nyvora.persistence.sqlite._state.dbfile as d\n"
        "assert pa.store_schema_version() == 35\n"
        "bad = [c for c in _calls if 'persistence/__init__' in c or 'persistence_assembly.py' in c or 'sqlite_support.py' in c or 'storage_' in c]\n"
        "assert not bad, bad\n"
        "print('G-NO-AUDIT-HOOK-OK calls=', len(_calls))\n"
    )
    rc, out, err = _run(code)
    assert rc == 0, (out, err[-3000:])
    assert "G-NO-AUDIT-HOOK-OK" in out


# ---------------------------------------------------------------- H
def test_h_loader_compatibility_real_modules():
    """Actual loaders/specs in this project: SourceFileLoader origins
    under src/nyvora, canonical spec.name, coherent __spec__/__loader__."""
    code = PREAMBLE + (
        "import persistence.sqlite._state.dbfile as d\n"
        "assert d.__spec__.name == 'persistence.sqlite._state.dbfile', d.__spec__.name\n"
        "assert 'src/nyvora/persistence' in d.__spec__.origin, d.__spec__.origin\n"
        "assert d.__loader__ is not None\n"
        "import nyvora.persistence_assembly as pa2\n"
        "assert pa2.__spec__.origin.endswith('src/nyvora/persistence_assembly.py'), pa2.__spec__.origin\n"
        "print('H-LOADER-OK')\n"
    )
    rc, out, err = _run(code)
    assert rc == 0, (out, err[-3000:])
    assert "H-LOADER-OK" in out


@pytest.mark.parametrize('prefix', ['', 'nyvora.'])
def test_ef_cycle_failure_cleanup(prefix):
    code = PREAMBLE + f'prefix = {prefix!r}\n' + r'''
import persistence, nyvora.persistence, tempfile, importlib, pathlib
with tempfile.TemporaryDirectory() as td:
    persistence.__path__.insert(0, td)
    name = 'persistence._cycle_retry'
    alias = 'nyvora.' + name
    path = pathlib.Path(td, '_cycle_retry.py')
    path.write_text('import importlib, sys\n'
                    'SELF = importlib.import_module("nyvora.persistence._cycle_retry")\n'
                    'assert SELF is sys.modules[__name__]\n'
                    'raise RuntimeError("failed after cycle")\n')
    try:
        importlib.import_module(prefix + name)
    except RuntimeError as exc:
        assert str(exc) == 'failed after cycle'
    else:
        raise AssertionError('expected failure')
    assert name not in sys.modules and alias not in sys.modules
    path.write_text('MARK = 42\n')
    module = importlib.import_module(alias)
    assert module.MARK == 42 and module is importlib.import_module(name)
'''
    rc, out, err = _run(code, timeout=15)
    assert not rc, err
