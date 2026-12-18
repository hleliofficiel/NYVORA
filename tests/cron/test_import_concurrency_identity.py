"""Cold Cron imports preserve identity, completion visibility and retryability."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import textwrap

import pytest

pytestmark = pytest.mark.platforms("posix")
_REPO = Path(__file__).resolve().parents[2]


def _run(code, *args):
    env = {**os.environ, "NYVORA_DISABLE_LAZY_INSTALLS": "1"}
    process = subprocess.Popen(
        [sys.executable, "-c", textwrap.dedent(code), *args], cwd=_REPO,
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True,
    )
    try:
        stdout, stderr = process.communicate(timeout=45)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
        pytest.fail(f"Cold import timed out\n{stdout}\n{stderr}")
    assert process.returncode == 0, stdout + stderr


@pytest.mark.parametrize("mode", ["legacy", "native", "mixed"])
def test_cold_children_converge_without_parent_lock_cycles(mode):
    for _ in range(3):
        _run(r"""
            import faulthandler, importlib, sys, threading
            faulthandler.dump_traceback_later(30)
            mode = sys.argv[1]
            children = ["jobs", "scheduler", "constants", "cancellation", "worker_bootstrap"]
            names = [("nyvora.cron." if mode == "native" or
                      mode == "mixed" and i % 2 else "cron.") + child
                     for i, child in enumerate(children)] * 2
            barrier = threading.Barrier(len(names))
            results, errors = [], []
            def load(name):
                try:
                    barrier.wait(timeout=15)
                    module = importlib.import_module(name)
                    results.append((name, module))
                except BaseException as error:
                    errors.append(error)
            threads = [threading.Thread(target=load, args=(name,)) for name in names]
            for thread in threads: thread.start()
            for thread in threads: thread.join()
            assert not errors, errors
            for name, module in results:
                canonical = name.removeprefix("nyvora.")
                assert module is importlib.import_module(canonical)
                assert module is importlib.import_module("nyvora." + canonical)
            parent = importlib.import_module("cron")
            assert parent is importlib.import_module("nyvora.cron")
            assert parent.tick is importlib.import_module("cron.scheduler").tick
            assert parent.create_job is importlib.import_module("cron.jobs").create_job
            assert "cron.delivery_queue" in sys.modules
            faulthandler.cancel_dump_traceback_later()
        """, mode)


@pytest.mark.parametrize("first", ["cron.constants", "nyvora.cron.constants"])
def test_other_spelling_cannot_observe_partially_executed_module(first):
    _run(r"""
        import faulthandler, importlib, sys, threading
        import nyvora
        from nyvora import _cron_identity as identity
        faulthandler.dump_traceback_later(30)
        # Boot the parent before instrumenting a fresh child execution.
        import cron
        for name in ("cron.constants", "nyvora.cron.constants"):
            sys.modules.pop(name, None)
        identity._COMPLETED.pop("cron.constants", None)
        original = identity._native_spec
        entered, release, started, finished = [threading.Event() for _ in range(4)]
        executions, results, errors = [], [], []
        class Delayed:
            def __init__(self, loader): self.loader = loader
            def create_module(self, spec): return self.loader.create_module(spec)
            def exec_module(self, module):
                executions.append(module)
                entered.set()
                assert release.wait(15)
                self.loader.exec_module(module)
            def __getattr__(self, name): return getattr(self.loader, name)
        def spec(name):
            value = original(name)
            if name == "cron.constants": value.loader = Delayed(value.loader)
            return value
        identity._native_spec = spec
        def load(name, second=False):
            try:
                if second: started.set()
                module = importlib.import_module(name)
                assert hasattr(module, "CLAIM_TTL_INACTIVITY_HEADROOM")
                results.append(module)
            except BaseException as error: errors.append(error)
            finally:
                if second: finished.set()
        first = sys.argv[1]
        second = "nyvora.cron.constants" if first == "cron.constants" else "cron.constants"
        a = threading.Thread(target=load, args=(first,))
        b = threading.Thread(target=load, args=(second, True))
        a.start(); assert entered.wait(15)
        b.start(); assert started.wait(15)
        try: assert not finished.wait(2), "paired import exposed an unfinished module"
        finally: release.set()
        a.join(); b.join()
        assert not errors, errors
        assert len(executions) == 1
        assert len(results) == 2 and results[0] is results[1]
        faulthandler.cancel_dump_traceback_later()
    """, first)


def test_failed_child_import_retries_once_and_converges():
    _run(r"""
        import importlib, sys
        import nyvora, cron
        from nyvora import _cron_identity as identity
        for name in ("cron.constants", "nyvora.cron.constants"):
            sys.modules.pop(name, None)
        identity._COMPLETED.pop("cron.constants", None)
        original = identity._native_spec
        attempts = []
        class FailOnce:
            def __init__(self, loader): self.loader = loader
            def create_module(self, spec): return self.loader.create_module(spec)
            def exec_module(self, module):
                attempts.append(module)
                if len(attempts) == 1: raise ImportError("injected Cron child failure")
                self.loader.exec_module(module)
            def __getattr__(self, name): return getattr(self.loader, name)
        def spec(name):
            value = original(name)
            if name == "cron.constants": value.loader = FailOnce(value.loader)
            return value
        identity._native_spec = spec
        try: importlib.import_module("nyvora.cron.constants")
        except ImportError as error: assert "injected Cron child failure" in str(error)
        else: raise AssertionError("injected failure was hidden")
        assert "cron.constants" not in identity._OWNERS
        module = importlib.import_module("cron.constants")
        assert module is importlib.import_module("nyvora.cron.constants")
        assert hasattr(module, "CLAIM_TTL_INACTIVITY_HEADROOM")
        assert len(attempts) == 2
    """)



def test_post_hook_child_waits_without_blocking_natural_parent():
    _run(r"""
        import faulthandler, importlib, sys, threading
        from importlib import _bootstrap as bootstrap
        faulthandler.dump_traceback_later(5)
        paused, resume, arrived = [threading.Event() for _ in range(3)]
        errors, results = [], []
        def trace(frame, event, arg):
            if (event == "line" and frame.f_globals.get("__name__") ==
                    "nyvora._cron_identity" and
                    bootstrap._find_and_load.__name__ == "_find_and_load_cron"):
                sys.settrace(None)
                paused.set()
                assert resume.wait(15)
            return trace
        def parent():
            try:
                sys.settrace(trace)
                results.append(importlib.import_module("cron"))
            except BaseException as error: errors.append(error)
        def child():
            try:
                results.append(importlib.import_module("cron.constants"))
            except BaseException as error: errors.append(error)
        a, b = threading.Thread(target=parent), threading.Thread(target=child)
        a.start(); assert paused.wait(15)
        identity = sys.modules["nyvora._cron_identity"]
        original_lock = bootstrap._get_module_lock("cron")
        original_get_lock = bootstrap._get_module_lock
        class ObservedParentLock:
            @property
            def owner(self): return original_lock.owner
            def acquire(self):
                if threading.current_thread() is b: arrived.set()
                return original_lock.acquire()
            def release(self): return original_lock.release()
        observed = ObservedParentLock()
        def get_lock(name):
            if name == "cron" and threading.current_thread() is b:
                return observed
            return original_get_lock(name)
        bootstrap._get_module_lock = get_lock
        b.start(); assert arrived.wait(15)
        # Child is at the actual parent-lock wait, after admission inspection.
        acquired = identity._IMPORT_ADMISSION.acquire(timeout=2)
        if acquired: identity._IMPORT_ADMISSION.release()
        resume.set()
        a.join(15); b.join(15)
        assert acquired, "child retained admission while waiting for parent"
        assert not a.is_alive() and not b.is_alive(), "late admission inversion"
        assert not errors, errors
        assert importlib.import_module("cron") is importlib.import_module("nyvora.cron")
        assert importlib.import_module("cron.constants") is importlib.import_module("nyvora.cron.constants")
        faulthandler.cancel_dump_traceback_later()
    """)


@pytest.mark.parametrize("first", ["cron", "nyvora.cron"])
@pytest.mark.parametrize("failures", [1, 2])
def test_failed_parent_never_remains_cached_under_other_spelling(first, failures):
    _run(r"""
        import importlib, sys
        import nyvora
        from nyvora import _cron_identity as identity
        from importlib import _bootstrap as bootstrap
        first, failures = sys.argv[1], int(sys.argv[2])
        original = identity._ParentCronLoader.exec_module
        attempts = []
        class Injected:
            def __init__(self, inner): self.inner = inner
            def exec_module(self, module):
                attempts.append(module)
                if len(attempts) <= failures:
                    raise ImportError("injected Cron parent failure")
                self.inner.exec_module(module)
            def __getattr__(self, name): return getattr(self.inner, name)
        def execute(self, module):
            self.inner = Injected(self.inner)
            return original(self, module)
        identity._ParentCronLoader.exec_module = execute
        other = "nyvora.cron" if first == "cron" else "cron"
        for name in [first, other][:failures]:
            try: importlib.import_module(name)
            except ImportError as error: assert "injected Cron parent failure" in str(error)
            else: raise AssertionError("parent failure bypassed")
            failed = attempts[-1]
            assert all(sys.modules.get(key) is not failed for key in ("cron", "nyvora.cron"))
            assert nyvora.__dict__.get("cron") is not failed
            assert identity._PARENT_OWNER is None
            assert not identity._OWNERS
            assert all(bootstrap._get_module_lock(key).owner is None
                       for key in ("cron", "nyvora.cron"))
        if failures == 1:
            module = importlib.import_module(other)
            assert module is importlib.import_module(first)
            assert module.__dict__["__cron_parent_body_done__"]
            assert len(attempts) == 2 and attempts[0] is not attempts[1]
        else:
            try: importlib.import_module(first)
            except ImportError as error: assert "injected Cron parent failure" in str(error)
            else: raise AssertionError("stored parent failure bypassed")
            assert len(attempts) == 2
    """, first, str(failures))


@pytest.mark.parametrize("first", ["cron.constants", "nyvora.cron.constants", "shim"])
@pytest.mark.parametrize("parent", ["cron", "nyvora.cron"])
def test_from_import_waits_for_child_body_completion(first, parent):
    _run(r"""
        import faulthandler, importlib, sys, threading
        import nyvora, cron
        from nyvora import _cron_identity as identity
        from importlib.machinery import PathFinder
        from importlib.util import module_from_spec
        faulthandler.dump_traceback_later(20)
        for name in ("cron.constants", "nyvora.cron.constants"):
            sys.modules.pop(name, None)
        cron.__dict__.pop("constants", None)
        identity._COMPLETED.pop("cron.constants", None)
        original = identity._native_spec
        entered, release, started, finished = [threading.Event() for _ in range(4)]
        results, errors, executions = [], [], []
        class Delayed:
            def __init__(self, loader): self.loader = loader
            def create_module(self, spec): return self.loader.create_module(spec)
            def exec_module(self, module):
                executions.append(module); entered.set()
                assert release.wait(15)
                self.loader.exec_module(module)
            def __getattr__(self, name): return getattr(self.loader, name)
        def spec(name):
            value = original(name)
            if name == "cron.constants": value.loader = Delayed(value.loader)
            return value
        identity._native_spec = spec
        def load():
            try:
                if sys.argv[1] == "shim":
                    value = PathFinder.find_spec("cron.constants", ["cron"])
                    from importlib import _bootstrap as bootstrap
                    with bootstrap._ModuleLockManager("cron.constants"):
                        results.append(bootstrap._load_unlocked(value))
                else: results.append(importlib.import_module(sys.argv[1]))
            except BaseException as error: errors.append(error)
        def from_import():
            try:
                started.set()
                namespace = {}
                exec("from " + sys.argv[2] + " import constants", namespace)
                results.append(namespace["constants"])
            except BaseException as error: errors.append(error)
            finally: finished.set()
        a, b = threading.Thread(target=load), threading.Thread(target=from_import)
        a.start(); assert entered.wait(15)
        b.start(); assert started.wait(15)
        try: assert not finished.wait(2), "from import exposed partial child"
        finally: release.set()
        a.join(15); b.join(15)
        assert not a.is_alive() and not b.is_alive()
        assert not errors, errors
        assert len(executions) == 1
        assert len(results) == 2 and results[0] is results[1]
        assert hasattr(results[0], "CLAIM_TTL_INACTIVITY_HEADROOM")
        faulthandler.cancel_dump_traceback_later()
    """, first, parent)


@pytest.mark.parametrize("first", ["cron", "nyvora.cron"])
@pytest.mark.parametrize("access", ["from", "builtin"])
def test_parent_import_waits_for_parent_body_completion(first, access):
    _run(r"""
        
        import importlib,sys,threading
        import nyvora
        from nyvora import _cron_identity as identity
        started,release,done=[threading.Event() for _ in range(3)]
        original=identity._ParentCronLoader.exec_module
        class Delay:
         def __init__(self,inner): self.inner=inner
         def exec_module(self,module):
          started.set();assert release.wait(12)
          return self.inner.exec_module(module)
         def __getattr__(self,name):return getattr(self.inner,name)
        def execute(self,module):
         self.inner=Delay(self.inner)
         return original(self,module)
        identity._ParentCronLoader.exec_module=execute
        results=[];errors=[]
        def load():
         try:results.append(importlib.import_module(sys.argv[1]))
         except BaseException as e:errors.append(e)
        def use():
         try:
          namespace = {}
          if sys.argv[2] == "from":
           exec("from nyvora import cron", namespace)
           module = namespace["cron"]
          else:
           module = __import__("cron")
          results.append(module)
          assert module.__dict__.get("__cron_parent_body_done__")
         except BaseException as e:errors.append(e)
         finally:done.set()
        a=threading.Thread(target=load);a.start();assert started.wait(12)
        b=threading.Thread(target=use);b.start()
        early=done.wait(2);release.set();a.join(12);b.join(12)
        assert not early
        assert not errors
        assert len(results)==2 and results[0] is results[1]
    """, first, access)



def test_pre_hook_worker_waiter_does_not_block_natural_parent_bootstrap():
    _run(r"""
        import faulthandler, importlib, sys, threading, time
        from importlib import _bootstrap as bootstrap
        faulthandler.dump_traceback_later(8)
        paused, resume = threading.Event(), threading.Event()
        errors, results = [], []
        def trace(frame, event, arg):
            if (event == "call" and frame.f_globals.get("__name__") == "cron"
                    and frame.f_code.co_filename.endswith("/cron/__init__.py")):
                sys.settrace(None)
                paused.set()
                assert resume.wait(15)
            return trace
        def parent():
            try:
                sys.settrace(trace)
                results.append(importlib.import_module("cron"))
            except BaseException as error: errors.append(error)
        def worker():
            try: results.append(importlib.import_module("cron.worker_bootstrap"))
            except BaseException as error: errors.append(error)
        a, b = threading.Thread(target=parent), threading.Thread(target=worker)
        a.start(); assert paused.wait(15)
        b.start()
        parent_lock = bootstrap._get_module_lock("cron")
        worker_lock = bootstrap._get_module_lock("cron.worker_bootstrap")
        deadline = time.monotonic() + 15
        while True:
            blocked = bootstrap._blocking_on.get(b.ident)
            if (worker_lock.owner == b.ident and (blocked is parent_lock
                    or isinstance(blocked, list) and parent_lock in blocked)):
                break
            assert time.monotonic() < deadline, "worker did not reach parent wait"
            threading.Event().wait(0.001)
        resume.set()
        a.join(15); b.join(15)
        assert not a.is_alive() and not b.is_alive()
        assert not errors, errors
        assert len(results) == 2
        assert importlib.import_module("cron") is importlib.import_module("nyvora.cron")
        assert importlib.import_module("cron.worker_bootstrap") is importlib.import_module("nyvora.cron.worker_bootstrap")
        assert parent_lock.owner is None and worker_lock.owner is None
        faulthandler.cancel_dump_traceback_later()
    """)
