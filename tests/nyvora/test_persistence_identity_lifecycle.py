"""From repo root: python tests/nyvora/test_persistence_identity_lifecycle.py self|fail canonical|alias."""
import subprocess
import sys
from pathlib import Path


def probe(case, order):
    import importlib
    import tempfile
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    sys.path[:0] = ['src', '.']
    import persistence
    import nyvora.persistence

    canonical = 'persistence._identity_subject'
    alias = 'nyvora.' + canonical
    outer, inner = (canonical, alias) if order == 'canonical' else (alias, canonical)
    peer = 'persistence._identity_peer'
    load = importlib.import_module
    entered, release = Event(), Event()  # test fixture only; peer never imports subject
    attempts, issues = [], []

    def snapshot(label):
        names = (canonical, alias)
        pair = tuple(sys.modules.get(k) for k in names)
        print(label, [id(m) if m is not None else None for m in pair], flush=True)
        return pair

    def check(label, expected, *objects):
        print(label, 'expected', id(expected), 'got', [id(m) for m in objects])
        if not all(m is expected and id(m) == id(expected) for m in objects):
            issues.append(label)

    def initialize(namespace):
        current = sys.modules[canonical]
        assert vars(current) is namespace
        attempts.append(current)
        snapshot('entry')
        nested = load(inner)
        check('recursive', current, nested, *snapshot('during'))
        if case == 'fail' and len(attempts) == 1:
            raise ValueError('intentional failure')
        namespace['ready'] = True

    def hold_peer():
        entered.set()
        assert release.wait(5)

    # The subprocess is __main__; temporary modules share only fixture callbacks.
    globals().update(initialize=initialize, hold_peer=hold_peer)
    with tempfile.TemporaryDirectory() as td, ThreadPoolExecutor(2) as pool:
        persistence.__path__.insert(0, td)
        Path(td, '_identity_subject.py').write_text('from __main__ import initialize\ninitialize(globals())\n')
        Path(td, '_identity_peer.py').write_text('from __main__ import hold_peer\nhold_peer()\n')
        assert snapshot('before') == (None, None)
        owner = pool.submit(load, peer)
        try:
            assert entered.wait(5)
            other = sys.modules[peer]
            if case == 'fail':
                try:
                    pool.submit(load, outer).result(5)
                except ValueError as exc:
                    assert str(exc) == 'intentional failure'
                else:
                    raise AssertionError('failure not propagated')
                snapshot('failed')
                stale = [k for k, v in sys.modules.copy().items()
                         if k in (canonical, alias) or v is attempts[0]]
                if stale or getattr(persistence, '_identity_subject', None) is attempts[0]:
                    issues.append(('stale', stale))
                check('other owner after failure', other, sys.modules.get(peer))
            result = pool.submit(load, outer).result(5)
            check('completed', result, *snapshot('completed'))
            check('lookup', result, load(inner), load(outer), *snapshot('after both'))
            assert result.ready and len(attempts) == (2 if case == 'fail' else 1)
            assert result is attempts[-1]
            if case == 'fail':
                assert attempts[0] is not result
            check('other owner', other, sys.modules.get(peer))
        finally:
            release.set()
        check('peer completed', other, owner.result(5), sys.modules.get(peer))
        assert not issues, issues


def run(case):
    failures = []
    for order in ('canonical', 'alias'):
        for _ in range(3):
            child = subprocess.run([sys.executable, __file__, case, order], cwd=Path(__file__).resolve().parents[2],
                                   capture_output=True, text=True, timeout=15)
            if child.returncode:
                failures.append((order, child.stdout, child.stderr))
    assert not failures, failures


def test_self_import():
    run('self')


def test_failed_circular_import():
    run('fail')


if __name__ == '__main__':
    probe(*sys.argv[1:])
