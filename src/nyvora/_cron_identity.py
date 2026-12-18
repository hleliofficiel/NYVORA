"""Give every logical redact module exactly one object and one execution.

Clone of the frozen persistence identity mechanism (via the redact/plugin
clones), narrowed to dotted prefix cron.<core>* (and nyvora.cron.* aliases).
Canonical spelling is the legacy `cron` name so class __module__ values and
pickle stay stable. Bare `cron` package init delegates to the legacy
origin through _ParentCronLoader (which only signals the parent gate);
gateway-delivery seam modules are never claimed or executed here; only
cron.* children in _CORE_MODULES (plus cron.scripts*) are.
"""

import os
import sys
import threading  # trace2
import typing  # Finish typing before any concurrent import.
import warnings
from importlib.machinery import PathFinder
from importlib.util import spec_from_file_location
from pathlib import Path

# Admission must precede CPython's child-lock/parent-import sequence.
# Finder and loader gates run too late: a cold child importer already owns
# its child lock while waiting for the eager parent's lock.  The parent
# then imports that child in its generation-pinned completion tail.
from importlib import _bootstrap as _import_bootstrap

_IMPORT_ADMISSION = threading.RLock()
_ADMITTED = threading.local()
_ORIGINAL_FIND_AND_LOAD = _import_bootstrap._find_and_load


def _find_and_load_cron(name, import_):
    if not (name == 'cron' or name.startswith('cron.')
            or name == 'nyvora.cron' or name.startswith('nyvora.cron.')):
        return _ORIGINAL_FIND_AND_LOAD(name, import_)
    ident = threading.get_ident()
    execution_lock = globals().get('_EXEC_LOCK')
    if (execution_lock is not None
            and execution_lock._recursion_count()
            and not getattr(_ADMITTED, 'active', False)):
        # A loader admitted before this hook already owns execution. Taking
        # admission now inverts against a hooked importer queued on execution.
        return _ORIGINAL_FIND_AND_LOAD(name, import_)
    while True:
        with _IMPORT_ADMISSION:
            parent_lock = _import_bootstrap._get_module_lock('cron')
            foreign = parent_lock.owner not in (None, ident)
            if not foreign:
                child_lock = _import_bootstrap._get_module_lock(name)
                child_owner = child_lock.owner
                if (name.startswith('cron.') and parent_lock.owner == ident
                        and child_owner not in (None, ident)
                        and name not in sys.modules):
                    blocked = _import_bootstrap._blocking_on.get(child_owner)
                    if (blocked is parent_lock or isinstance(blocked, list)
                            and parent_lock in blocked):
                        return _import_bootstrap._find_and_load_unlocked(name, import_)
                previous = getattr(_ADMITTED, 'active', False)
                _ADMITTED.active = True
                try:
                    return _ORIGINAL_FIND_AND_LOAD(name, import_)
                finally:
                    _ADMITTED.active = previous
        # Natural parent predates admission; it needs this same domain for its
        # eager children. Wait outside it and recheck after acquiring again.
        parent_lock.acquire()
        parent_lock.release()


_import_bootstrap._find_and_load = _find_and_load_cron

_CORE_MODULES = frozenset({'blueprint_catalog', 'blueprint_plugins', 'cancellation', 'constants', 'dispatch_hold', 'env_settings', 'execution_identity', 'executions', 'extra_fire', 'fire_claim_loss', 'incidents', 'job_args', 'job_definition', 'jobs', 'jobs_error_text', 'jobs_invariants', 'jobs_model_pin', 'jobs_normalize', 'jobs_oneshot_diagnostics', 'jobs_time', 'jobs_tristate', 'lifecycle_guard', 'missed_runs', 'monitor', 'notepad', 'occurrences', 'plugin_api', 'prompt_scan', 'quota_hold', 'scheduler', 'scheduler_adoption', 'scheduler_bookkeeping', 'scheduler_detached_worker', 'scheduler_diagnostics', 'scheduler_failure_copy', 'scheduler_liveness', 'scheduler_prompt', 'scheduler_provider', 'scheduler_script', 'scheduler_session_cleanup', 'scheduler_thread', 'scheduler_tick', 'scheduler_turn_verdict', 'scheduler_worker_env', 'scheduler_worker_failure', 'scheduler_worktree_maintenance', 'scripts', 'skill_blueprints', 'store_health', 'suggestion_catalog', 'suggestions', 'unreachable_retry', 'worker_bootstrap'})


class _EarlyFinder:
    """Finder shim installed the moment this module starts executing.

    ``nyvora/__init__`` pre-publishes the partially-initialised parent
    in ``sys.modules`` before importing this module, so a concurrent
    ``nyvora.<root>`` importer can reach ``_find_and_load_unlocked``
    (parent already present -> import skipped) and search specs while
    this module is still loading.  Without a finder already in
    ``sys.meta_path``, PathFinder would load the native file directly
    under the alias name, creating a second module object.  This shim
    delegates to ``_CronFinder`` as soon as it exists; until
    then (a same-process, sub-execution window) persistence-root
    queries spin briefly until the real finder appears.
    """

    @staticmethod
    def _claimed(canonical):
        parts = canonical.split('.')
        return len(parts) >= 2 and parts[0] == 'cron' and parts[1] in _CORE_MODULES

    @staticmethod
    def find_spec(fullname, path=None, target=None):
        real = globals().get('_CronFinder')
        if real is not None:
            return real.find_spec(fullname, path, target)
        canonical = fullname[7:] if fullname.startswith('nyvora.') else fullname
        if not _EarlyFinder._claimed(canonical):
            return None
        # Real finder not defined yet (this module still executing in
        # another thread): wait for it rather than letting PathFinder
        # claim the alias natively.  Bounded by that thread's import.
        for _ in range(100000):
            real = globals().get('_CronFinder')
            if real is not None:
                return real.find_spec(fullname, path, target)
        return None


if _EarlyFinder not in sys.meta_path:
    sys.meta_path.insert(0, _EarlyFinder)

# IMPORT AUDIT HOOK (parent-gate serialization before locks):
# CPython's _find_and_load acquires a child's _ModuleLockManager
# lock BEFORE _find_and_load_unlocked imports an initializing
# parent -- a claimant for cron.X started while `cron` natural-
# loads on another thread therefore holds cron.X while blocked on
# the parent lock, and the loader's eager `from cron.X` blocks on
# cron.X: no finder/shim hook runs in between (proven holder stack
# in _find_and_load_unlocked parent-import).  The 'import' audit
# event fires at _gcd_import entry, BEFORE any child lock is held:
# wait there (bounded poll, holding nothing) until a cross-thread
# initializing parent completes.  Same-thread (we own the cron
# lock) and absent/ready parents return immediately.  Installed
# once at module import; failures are silent (never break imports).
_AUDIT_INSTALLED = False
def _cron_import_audit_hook(event, args):
    if event != 'import' or not args:
        return
    fullname = args[0]
    if not isinstance(fullname, str):
        return
    _is_child = fullname.startswith('cron.') or fullname.startswith('nyvora.cron.')
    _is_parent = fullname == 'cron'
    if not (_is_child or _is_parent):
        return
    _arel = []  # nested-parent release removed (count races); wait-only
    if _is_parent:
        # Nested parent import: this thread may hold child locks;
        # waiting here would park holding them (same cycle).  The
        # top-level child audit already serialized entry; nested
        # blocks resolve via finder/gate releases once running.
        return
    try:
        _cron_import_audit_wait(_is_child)
    except Exception:
        pass
    finally:
        # Inline bounded restore (NOT _restore_lock: not yet defined
        # if an import event fires during this module's own load).
        for _lk in _arel:
            try:
                import time as _tr
                _dl = _tr.monotonic() + 5.0
                _wid3 = threading.get_ident()
                while _tr.monotonic() < _dl:
                    _o = getattr(_lk, 'owner', None)
                    if _o is None or _o == _wid3:
                        _lk.acquire()
                        break
                    threading.Event().wait(0.001)
            except Exception:
                pass


def _cron_import_audit_wait(_is_child):
    try:
        execution_lock = globals().get('_EXEC_LOCK')
        if execution_lock is not None and execution_lock._recursion_count():
            return
        par = sys.modules.get('cron')
        if par is None:
            # Publish race: another thread may publish the parent
            # between this audit and _gcd_import's parent check,
            # after which _find_and_load_unlocked would block on the
            # parent lock while holding our child lock.  Grace-wait
            # briefly for appearance; if it appears without tick,
            # fall through to the tick wait below.  If it never
            # appears, we are the loader -- proceed (gcd imports
            # the parent on this thread, holding no child lock).
            import time as _tg
            _gdl = _tg.monotonic() + 3.0
            while _tg.monotonic() < _gdl:
                par = sys.modules.get('cron')
                if par is not None:
                    break
                threading.Event().wait(0.002)
            if par is None:
                return
        # Wait condition is LOCK OWNERSHIP (not _initializing: the
        # natural spec's _initializing reads False during its eager
        # body in 3.14 probes -- ownership is the reliable signal).
        # Exit when parent ready (tick bound + lock free) or lock
        # released.  Bounded 30s.
        from importlib import _bootstrap as _cpa
        _clock = _cpa._get_module_lock('cron')
        _aclock = _cpa._get_module_lock('nyvora.cron')
        owner = getattr(_clock, 'owner', None)
        _aowner = getattr(_aclock, 'owner', None)
        _me = threading.get_ident()
        if owner == _me or _aowner == _me:
            return
        # Loader thread via _PARENT_IN_PROGRESS_THREAD (parent exec
        # may run under the alias lock / pre-acquired locks while the
        # canonical lock shows another owner during temp-releases).
        try:
            if _PARENT_IN_PROGRESS_THREAD == _me:
                return
            if _in_child_frame(_me):
                return
            if getattr(_EXEC_LOCK, '_owner', None) == _me:
                return
        except Exception:
            pass
        if _parent_body_done(par):
            return
        # Wait while parent exists without body-done marker (covers owner=None
        # during gate-owner temp-release windows).  Holding nothing
        # at top-level audit time, so waiting here is deadlock-free.
        import time as _ta
        deadline = _ta.monotonic() + 30.0
        while _ta.monotonic() < deadline:
            par = sys.modules.get('cron')
            if par is None:
                return
            if _parent_body_done(par):
                return
            if getattr(_clock, 'owner', None) == _me or getattr(_aclock, 'owner', None) == _me:
                return
            try:
                if _PARENT_IN_PROGRESS_THREAD == _me or _in_child_frame(_me) or getattr(_EXEC_LOCK, '_owner', None) == _me:
                    return
            except Exception:
                pass
            threading.Event().wait(0.002)
    except Exception:
        return
try:
    sys.addaudithook(_cron_import_audit_hook)
    _AUDIT_INSTALLED = True
except Exception:
    pass

_NATIVE = Path(__file__).resolve().parent
def _parent_body_done(parent):
    """True iff the legacy parent body finished executing.

    Reads the package *dict* only (``dict.get``), never ``hasattr``:
    the parent is lazy (PEP 562 ``__getattr__``), so an attribute probe
    for ``tick`` would import ``cron.scheduler`` from inside a gate
    check -- re-introducing the exact parent/child lock cycle the lazy
    parent exists to remove.  The marker ``__cron_parent_body_done__``
    is set as the last statement of the legacy body; a natural
    (pre-finder) parent load sets it identically.  A parent without
    the marker (mid-execution or foreign stub) is NOT done.
    """
    try:
        return parent.__dict__.get('__cron_parent_body_done__') is True
    except Exception:
        return False


def _claimed(canonical):
    parts = canonical.split('.')
    return len(parts) >= 2 and parts[0] == 'cron' and parts[1] in _CORE_MODULES


_LEGACY_WARNED = set()
_LEGACY_LOCK = threading.Lock()

# canonical -> (owner_ident, done_event, module)
_OWNERS = {}


def _requested_is_canonical(module, canonical):
    return getattr(module, '__name__', canonical) == canonical


def _acquire_paired_lock(paired):
    """Take the paired spelling's CPython import lock, blocking (O2b).

    Contract (mirrors the proven O2b model): a plain
    ``lock.acquire()`` with NO kwargs -- CPython's ``_ModuleLock.acquire``
    takes none on 3.11-3.14, so ``blocking=False`` raises TypeError --
    called OUTSIDE ``_OWNERS_LOCK`` by the owner-elect thread, which
    already holds the requested spelling's lock via its outer import
    frame.  Blocking lets CPython's own ``_blocking_on`` deadlock
    detector see a genuine cross-name cycle and raise
    ``_DeadlockError`` instead of hanging invisibly.  On ANY exception
    (``_DeadlockError`` or a lock-layer surprise) this helper degrades
    to ``[]`` and the caller proceeds on the Event mechanism alone per
    the proven model; a ``_DeadlockError`` raised later, during body
    execution, propagates outward through ``_Execution.__exit__``'s
    failure cleanup (slot popped, spellings forgotten, event set,
    paired locks released exactly once).

    Returns ``[lock]`` on success, ``[]`` on degrade.
    """
    try:
        from importlib import _bootstrap as _cp
    except Exception:
        return []
    try:
        lock = _cp._get_module_lock(paired)
        lock.acquire()
    except Exception as exc:
        # Retry once on the detector's _DeadlockError: the cycle it
        # reports needs the other thread to make progress first; a
        # brief yield then one re-acquire unblocks without changing
        # the proven degrade semantics on any other failure.
        if type(exc).__name__ != '_DeadlockError':
            return []
        threading.Event().wait(0.002)
        try:
            lock.acquire()
        except Exception:
            return []
    return [lock]


def _temporarily_release_lock(name):
    """Release this thread's hold on CPython's lock for *name*, if any.

    Used by waiters: while blocked on the owner's Event (invisible to
    CPython's deadlock detector), holding the requested spelling's lock
    can invert against the owner trying to take that same lock as its
    paired lock.  Releasing it for the duration of the wait lets the
    owner proceed; the waiter re-acquires it afterwards (the outer
    _ModuleLockManager then releases its own hold as usual, net count
    unchanged).  Returns the lock object, or None if not held by us.
    """
    try:
        from importlib import _bootstrap as _cp
        lock = _cp._get_module_lock(name)
        if getattr(lock, 'owner', None) == threading.get_ident():
            _note_lock_release(lock)
            lock.release()
            return lock
    except Exception:
        pass
    return None


def _restore_lock(lock, timeout=5.0):
    """Re-acquire a temporarily released import lock (bounded owner-poll).

    Kept bounded/polling ONLY for the parent-gate wait, where the rival
    holder is another waiter restoring the SAME lock object or the gate
    owner's outer frame in opposite order; a plain blocking acquire
    could park this thread in ``_blocking_on`` while holding a lock the
    rival restorer needs (the count-stealing RuntimeError class).
    OWNER-EXACT RULE: ``owner is None`` alone is NOT sufficient --
    any rival restorer could take the free lock and have its outer
    frame release this thread's count (proven RuntimeError class:
    same-spelling waiters racing one _ModuleLock object; legacy-only
    N=2 fails deterministically).  Restore is therefore credit-
    gated per lock object: only the thread holding a pending
    restore credit for THIS lock may acquire it when free (credits
    issued in _note_lock_release before the release, consumed on
    successful restore).  Threads without a credit (exec-lock paths
    where the frame legitimately owns the count already, owner ==
    us) acquire directly.  On timeout give up (return False). 
    """
    if lock is None:
        return True
    import time as _time
    _end = _time.monotonic() + max(timeout or 0.0, 0.0)
    _ident = threading.get_ident()
    _key = id(lock)
    while True:
        try:
            owner = getattr(lock, 'owner', None)
            if owner == _ident:
                lock.acquire()
                return True
            if owner is None:
                with _RESTORE_LOCK:
                    _holders = _RESTORE_CREDIT.get(_key)
                    _mine = bool(_holders) and _ident in _holders
                if _mine:
                    lock.acquire()
                    with _RESTORE_LOCK:
                        _h = _RESTORE_CREDIT.get(_key)
                        if _h and _ident in _h:
                            _h.remove(_ident)
                    return True
        except Exception:
            return False
        if _time.monotonic() >= _end:
            return False
        threading.Event().wait(0.001)


def _note_lock_release(lock):
    """Register this thread's restore credit for *lock* (pre-release)."""
    if lock is None:
        return
    _ident = threading.get_ident()
    with _RESTORE_LOCK:
        _RESTORE_CREDIT.setdefault(id(lock), []).append(_ident)


def _publish_parent_attr(fullname, module):
    """Mirror a sys.modules publication onto the parent package attr.

    CPython sets ``parent.<leaf>`` when it loads a submodule normally;
    this module keeps the canonical ``__name__`` while publishing under
    both spellings, so the non-canonical parent (``nyvora`` for
    ``nyvora.persistence``) never gains the attribute and plain
    attribute access (``nyvora.persistence``) raises AttributeError
    even though sys.modules identity is correct.  Set it guarded:
    only when the parent already exists in sys.modules (never create
    a module), only for this exact object (never clobber a sibling
    owned elsewhere).  Failures are swallowed -- attribute mirroring
    must never break an import.
    """
    parent_name, _, leaf = fullname.rpartition('.')
    if not parent_name or not leaf:
        return
    parent = sys.modules.get(parent_name)
    if parent is None:
        return
    try:
        if parent.__dict__.get(leaf) is not module:
            setattr(parent, leaf, module)
    except Exception:
        pass


def _publish_both(canonical, alias, module):
    """Publish *module* under both spellings + parent attributes."""
    sys.modules[canonical] = module
    sys.modules[alias] = module
    _publish_parent_attr(canonical, module)
    _publish_parent_attr(alias, module)


def _release_import_locks(held):
    for lock in reversed(held or ()):
        try:
            lock.release()
        except Exception:
            pass
# canonical -> completed module object (permanent, per process).  Set by
# the owner under _OWNERS_LOCK *before* signalling waiters; consulted
# under the same lock by every later claim, so a thread can never claim
# ownership of an already-completed module and re-execute it -- the
# double-execution race that survived claim-time revalidation.
_COMPLETED = {}
_OWNERS_LOCK = threading.Lock()
# Restore credits: id(lock) -> [thread idents with a pending restore].
# Guards the owner-exact rule in _restore_lock (see its docstring).
_RESTORE_LOCK = threading.Lock()
_RESTORE_CREDIT = {}
# Dedicated lock for the claim->paired-lock acquisition sequence.  Held
# across _acquire_paired_lock so the owner slot and the paired CPython
# lock become visible atomically: no thread can observe "owner exists,
# paired lock free" and fast-path to a partial module.  RLock because
# nested same-thread imports re-enter the claim path.
_CLAIM_LOCK = threading.RLock()
# Serializes claimed-child execution entry (taken AFTER the parent
# gate, held until _Execution.__exit__).  CPython's paired-lock
# detector kills cross-thread child cycles (scheduler->
# fire_claim_loss->cancellation vs a direct child import); running
# one claimed execution at a time makes every nested import a
# same-thread re-entry, which _Execution 'self' already converges.
# Threads queued here temporarily release their requested-spelling
# CPython lock so the executing thread's nested imports can take it.
#
# INVARIANT (exec-lock ordering): _EXEC_LOCK is acquired in
# _Execution.__enter__ owner-elect path BEFORE the paired CPython
# acquire (_acquire_paired_lock) and BEFORE any publish, and the
# parent eager thread holds it for its whole __init__ execution
# (see _ParentCronLoader.exec_module).  Claimants for DIFFERENT
# children therefore queue on _EXEC_LOCK WITHOUT holding CPython
# locks (requested temp-released, paired not yet taken, since
# exec-lock precedes paired in __enter__ order: exec-lock -> paired
# -> publish).  The exec-lock holder can acquire any child Python
# lock freely.  No thread ever blocks in _blocking_on while holding
# a lock another thread needs, so CPython's _DeadlockError becomes
# unreachable on these paths (paired acquires degrade to [] under
# the eager/nested check as a belt-and-braces guard).
_EXEC_LOCK = threading.RLock()


def _pair(fullname):
    """Return ``(canonical, alias)`` for a cron-prefixed dotted name."""
    if fullname.startswith('nyvora.'):
        return fullname[7:], fullname
    return fullname, 'nyvora.' + fullname


def _warn_legacy(canonical):
    parts = canonical.split('.')
    root = '.'.join(parts[:2]) if len(parts) >= 2 else parts[0]
    with _LEGACY_LOCK:
        if root in _LEGACY_WARNED:
            return
        _LEGACY_WARNED.add(root)
    warnings.warn(
        f"{root} is a deprecated compatibility name; import "
        f"nyvora.{root} instead. The legacy name keeps working.",
        DeprecationWarning,
        stacklevel=3,
    )


def _forget_failed(canonical, alias, module):
    """Remove paired entries only while they still point at *module*."""
    module.__dict__.pop('_nyvora_cron_loaded', None)
    module.__dict__.pop('_nyvora_cron_executing', None)
    module.__dict__.pop('_nyvora_cron_owner', None)
    for name in (canonical, alias):
        if sys.modules.get(name) is module:
            del sys.modules[name]
    # Both spellings share the object, so a failed first import can leave
    # the child attribute on *either* parent package; clear both, guarded
    # by identity so a sibling owned by another thread is never removed.
    for parent_name in (canonical.rpartition('.')[0], alias.rpartition('.')[0]):
        if not parent_name:
            continue
        parent = sys.modules.get(parent_name)
        leaf = canonical.rpartition('.')[2]
        if parent is not None and getattr(parent, leaf, None) is module:
            try:
                delattr(parent, leaf)
            except AttributeError:
                pass


def _native_origin(canonical):
    """Filesystem origin of the canonical source, or None."""
    if '.' not in canonical:
        source = canonical + '.py'
        origin = _NATIVE / source
        return origin if origin.is_file() else None
    candidate = _NATIVE / canonical.replace('.', '/')
    if (candidate / '__init__.py').is_file():
        return candidate / '__init__.py'
    source = candidate.with_suffix('.py')
    return source if source.is_file() else None


def _ensure_parent(canonical):
    """Publish the native directory on every ancestor of *canonical*.

    Cross-spelling concurrent first imports race here: sys.modules gains
    the parent package object *before* a legacy-shim execution rewrites
    its ``__path__`` to the native tree, so a concurrent child import
    through the paired spelling reads the stale shim path and finds
    nothing.  Prepending the native directory (without removing entries
    a caller deliberately injected) makes the child resolvable from the
    first moment the parent object is visible.  No module is created,
    executed, or locked here.
    """
    parts = canonical.split('.')
    for depth in range(1, len(parts)):
        ancestor = '.'.join(parts[:depth])
        directory = _NATIVE / ancestor.replace('.', '/')
        if not (directory / '__init__.py').is_file():
            continue
        native_path = str(directory)
        for name in (ancestor, 'nyvora.' + ancestor):
            module = sys.modules.get(name)
            if module is None:
                continue
            current = getattr(module, '__path__', None)
            if current is None:
                module.__path__ = [native_path]
            elif native_path not in [str(p) for p in current]:
                try:
                    module.__path__ = [native_path, *current]
                except TypeError:
                    module.__path__ = [native_path]


def _native_spec(canonical):
    """Spec for the canonical source, using the normal finder for children."""
    origin = _native_origin(canonical)
    if origin is None:
        return None
    if '.' not in canonical:
        return spec_from_file_location(canonical, origin)
    parent = sys.modules.get(canonical.rpartition('.')[0])
    path = getattr(parent, '__path__', None)
    if path is None:
        # Canonical parent not loaded (native-first: nyvora.agent loaded,
        # legacy `agent` not). Fall back to a direct spec by origin; the
        # frozen persistence code could assume the parent was loaded.
        return spec_from_file_location(
            canonical, origin,
            submodule_search_locations=[str(origin.parent)] if origin.name == '__init__.py' else None,
        )
    spec = PathFinder.find_spec(canonical, path)
    if spec is not None and spec.origin is not None and str(_NATIVE) in str(Path(spec.origin)):
        try:
            if Path(spec.origin).resolve() == origin.resolve():
                return spec
        except OSError:
            pass
    return spec_from_file_location(
        canonical, origin,
        submodule_search_locations=[str(origin.parent)] if origin.name == '__init__.py' else None,
    )


def _claim(canonical, module=None):
    """Atomically claim execution ownership for *canonical*.

    Returns ``('owner', event)`` if this thread now owns execution,
    ``('self', event, module)`` for same-thread circular re-entry, or
    ``('wait', event, module)`` to wait on the owning thread's event.
    The module object handed to the loader is recorded atomically with
    the claim, so a same-thread re-entry through the paired spelling
    always sees the executing object -- never a stale None that would
    make it fall back to its own fresh object and double-execute.
    """
    ident = threading.get_ident()
    with _CLAIM_LOCK:
        # Take the paired spelling's CPython lock BEFORE publishing the
        # owner slot, still under _CLAIM_LOCK.  Publishing the slot
        # first left a window where a paired-spelling importer could
        # observe the owner, find the paired lock free, and fast-path
        # to the partial module.  Order everywhere:
        # _CLAIM_LOCK -> paired CPython lock -> _OWNERS_LOCK.
        # The completed/owner check and the slot publish below happen
        # in ONE _OWNERS_LOCK acquisition, so the check and the grant
        # cannot straddle the first owner's publish+release (the
        # surviving double-execution race: a late thread won 'owner'
        # after release and executed a second time).
        held = []
        try:
            # Single atomic check-and-grant: _COMPLETED lookup, owner
            # lookup, and slot publish in ONE _OWNERS_LOCK acquisition.
            # (Previously the check and the grant were split across a
            # lock drop, letting a late thread win 'owner' in the gap
            # after the first owner's publish+release and execute a
            # second time -- the surviving BCI double execution.)
            with _OWNERS_LOCK:
                completed = _COMPLETED.get(canonical)
                if completed is not None and module is not completed:
                    return ('done', None, completed)
                entry = _OWNERS.get(canonical)
                if entry is not None:
                    owner, event, owner_module = entry
                    if owner == ident:
                        return ('self', event, owner_module)
                    return ('wait', event, owner_module)
                event = threading.Event()
                _OWNERS[canonical] = (ident, event, module)
                return ('owner', event, held)
        except BaseException:
            _release_import_locks(held)
            raise


def _set_owner_module(canonical, module):
    with _OWNERS_LOCK:
        entry = _OWNERS.get(canonical)
        if entry is not None:
            _OWNERS[canonical] = (entry[0], entry[1], module)


def _release_ownsership(canonical, ident=None, event=None):
    """Release only *our* ownership slot.

    Guarded by identity+event: if a newer claim has already replaced
    this slot (possible after an adopter released a slot it had just
    claimed, racing the real owner), popping unconditionally would
    delete the live owner's entry and allow a third execution.  Only
    pop when the entry is still exactly ours.
    """
    with _OWNERS_LOCK:
        entry = _OWNERS.get(canonical)
        if entry is None:
            return
        # Never delete a slot owned by a different thread, even when the
        # caller passed no guard: an adopter that claimed-and-released
        # must not be able to evict the real owner's slot (that allowed
        # a third execution under concurrency).
        if entry[0] != threading.get_ident():
            return
        if ident is not None and entry[0] != ident:
            return
        if event is not None and entry[1] is not event:
            return
        _OWNERS.pop(canonical, None)


class _ClaimLost(Exception):
    """Owner-elect lost its slot during the O2b paired-acquire window."""


class _Execution:
    """Single-owner execution gate for one logical module.

    Entered with the fresh module object importlib handed the loader for
    the requested spelling.  Exactly one thread -- across both spellings
    and both entry paths (finder loader and legacy shim ``execute()``) --
    wins ownership and executes the native source; ``should_execute`` is
    False for everyone else.  Non-owners converge on the single completed
    object via ``_COMPLETED``:

    * a thread that arrives *after* completion adopts it immediately;
    * a thread that arrives *during* execution waits on the owner's
      private Event, then adopts the completed object (or retries after
      a failure cleared the registry entries);
    * the owning thread itself, re-entering through the paired spelling
      during a circular import, returns the executing object as-is --
      never a second execution, never a dict copy.

    Adoption is deliberately *identity-only*: the completed object is
    published under both spellings and deeper code that holds it sees the
    same object.  Dict copies are never used to manufacture convergence,
    because a copied dict is a second module object in every way that
    matters (identity checks, patch targets, ``__spec__`` coherence).

    Waiting is done on a private Event while holding no persistence
    lock, so the owner's progress can never invert against a waiter.
    Same-thread re-entry is recognised by thread identity.
    """

    def __init__(self, module, canonical, alias, requested):
        self.module = module
        self.canonical = canonical
        self.alias = alias
        self.requested = requested
        self.should_execute = False
        self._event = None
        self._owns = False
        self._cp_locks = []
        self._exec_held = False

    def _adopt(self, completed):
        _publish_both(self.canonical, self.alias, completed)
        # Point the fresh object importlib handed us at the completed
        # state so this import frame returns the shared object.  The
        # frame's own module object is discarded by importlib's
        # post-exec re-registration (sys.modules[spec.name] already
        # points at `completed`), so no second object survives.
        _saved = {k: self.module.__dict__[k] for k in ('_sys', '_Path', '_src', '_execute', '_nyvora') if k in self.module.__dict__}
        self.module.__dict__.clear()
        self.module.__dict__.update(completed.__dict__)
        self.module.__dict__.update(_saved)
        self.module.__dict__['_nyvora_cron_adopted'] = True

    def __enter__(self):
        module, canonical, alias = self.module, self.canonical, self.alias
        ident = threading.get_ident()
        # Canonical-parent gate (cron-only): ONE place, the head of
        # __enter__, through which every claimed execution passes
        # (finder loader and legacy shim execute() alike).  No child
        # claims or executes on any thread until legacy `cron` has
        # finished executing (see _await_parent_load).  This supersedes
        # the former yield-before-claim _initializing polling inside
        # the claim loop below and in execute().
        # Registration AFTER the gate: the gate must see this frame as
        # not-yet-active on first entry (else it skips itself); nested
        # imports during execution below then see it as active.
        #
        # EXEC-LOCK BEFORE PARENT GATE (ordering fix): claimants for
        # different children must queue on _EXEC_LOCK *before* the
        # parent gate, releasing BOTH spellings' CPython locks, or
        # the eager parent thread blocks in _find_and_load's outer
        # _ModuleLockManager acquire for a child lock held by a
        # gated claimant -> _DeadlockError inside cron/__init__
        # (proven: legacy N=2, _ModuleLock('cron.jobs') acquire at
        # _find_and_load line 1368).  Order: exec-lock (queue,
        # locks released) -> parent gate -> paired (degraded under
        # exec-lock) -> publish.  Same-thread re-entry fast-paths.
        # OWNERSHIP CHECK (fix): _EXEC_LOCK._is_owned() returns True
        # if ANY thread owns the RLock (it reports owned-state, not
        # owner-identity).  The former fast-path therefore re-entered
        # for OTHER threads' holds, letting a claimant proceed
        # concurrently with the eager loader (proven: w1 entered with
        # owned=True while w0 held it -> _DeadlockError cycle).
        # Correct re-entry test: acquire(blocking=False) succeeds
        # immediately for the owner thread (re-entrant) AND for a
        # free lock; on failure this thread must QUEUE.  Distinguish
        # free vs owned-by-other by trying non-blocking first, then
        # checking _is_owned(): free->acquired (fast win); failure +
        # owned->queue with locks released.  (Owner re-entry:
        # non-blocking succeeds, _is_owned True, and we correctly
        # hold a new count -- indistinguishable from free-win, which
        # is fine: both are legitimate holds.)
        # EAGER-PARENT NEVER QUEUES ON _EXEC_LOCK (proven mixed N=10):
        # the thread executing the legacy parent body
        # (_PARENT_IN_PROGRESS_THREAD, set by _ParentCronLoader around
        # the whole __init__ exec; also covers the gate-owner's
        # import_module('cron') which re-enters this loader) must
        # proceed re-entrantly.  Queueing releases its cron locks and
        # parks on _EXEC_LOCK held by a gate waiter (_await_parent_load
        # -> _wait_permanent_event) that is itself waiting for THIS
        # parent to finish -- a cycle invisible to CPython's detector
        # (parent thread parked at __enter__ line 716 inside the
        # tail import delivery_queue -> executions while the exec
        # holder waited on _PARENT_EVENT).  For that thread the
        # non-blocking try below re-enters when it already holds the
        # lock (parent exec holds it); when a gate waiter holds it
        # the try fails -- that waiter releases ALL held cron locks
        # and the parent body is the only progress-maker, so the
        # waiter must yield via the event re-check: fall through to
        # the gate WITHOUT the exec lock (gate skips same-thread),
        # claim loop 'self'/adopt converges, and __exit__ releases
        # only if _exec_held was set by us.
        _is_eager_parent = (_PARENT_IN_PROGRESS_THREAD == ident)
        if not _is_eager_parent:
            # Natural (pre-finder) parent load: no _ParentCronLoader
            # marker is set, but this thread owns the `cron` module
            # lock -- it IS the parent loader (same trusted signal as
            # the gate's natural-load skip, proven mixed N=10 small
            # repro: shim execute() nested under the parent frame
            # queued on _EXEC_LOCK held by a gate waiter that needed
            # this very body to finish).
            try:
                from importlib import _bootstrap as _cpnat
                if getattr(_cpnat._get_module_lock('cron'), 'owner', None) == ident:
                    _is_eager_parent = True
            except Exception:
                pass
        if not _is_eager_parent:
            # NO FAST PATH: a non-eager thread must NEVER enter the
            # parent gate or claim loop holding its requested CPython
            # lock.  The former fast-path winner proceeded holding
            # those locks; when the parent later became ready the
            # gate's own release/restore then raced a second restorer
            # for the same _ModuleLock count (proven _DeadlockError
            # + count-stealing on legacy N=2).  Uniform queue path:
            # release BOTH spellings' locks first, queue on
            # _EXEC_LOCK holding nothing, restore after.  The eager
            # parent thread is the sole exempt execution path.
            if _EXEC_LOCK.acquire(blocking=False):
                self._exec_held = True
                _stmplk = _temporarily_release_lock(self.requested)
                _stpaired = alias if self.requested == canonical else canonical
                _stmplk2 = _temporarily_release_lock(_stpaired) if _stpaired != self.requested else None
                try:
                    _await_parent_load(self.requested, module)
                finally:
                    if _stmplk2 is not None:
                        _restore_lock(_stmplk2)
                    if _stmplk is not None:
                        _restore_lock(_stmplk)
                _register_child_frame()
                try:
                    return self._enter_claim_loop()
                except BaseException:
                    self._exec_held = False
                    _EXEC_LOCK.release()
                    raise
                finally:
                    _unregister_child_frame()
            _relq, _stq = _release_all_my_cron_locks(self.requested, module)
            try:
                _EXEC_LOCK.acquire()
            finally:
                for _lk in _relq:
                    _restore_lock(_lk)
                if _stq is not None and self.requested not in sys.modules:
                    sys.modules[self.requested] = _stq
            self._exec_held = True
        else:
            # Eager-parent thread without the exec lock (a gate waiter
            # holds it and is parked on _PARENT_EVENT with all cron
            # locks released): try once more non-blocking -- the
            # waiter cannot progress while we run, and once the
            # parent body completes it signals and releases.  If the
            # try still fails, proceed WITHOUT holding _exec_held;
            # _Execution.__exit__ then skips the release (guarded by
            # _exec_held) and the holder releases its own count.
            if _EXEC_LOCK.acquire(blocking=False):
                self._exec_held = True
        try:
            _await_parent_load(self.requested, module)
        except BaseException:
            if self._exec_held:
                self._exec_held = False
                _EXEC_LOCK.release()
            raise
        _register_child_frame()
        try:
            return self._enter_claim_loop()
        except BaseException:
            if self._exec_held:
                self._exec_held = False
                _EXEC_LOCK.release()
            raise
        finally:
            _unregister_child_frame()

    def _enter_claim_loop(self):
        module, canonical, alias = self.module, self.canonical, self.alias
        ident = threading.get_ident()
        # Foreign-load adoption (pre-finder window): a concurrent
        # PathFinder load of the alias may already have completed (or
        # be in flight) under the other spelling before this finder
        # was installed.  If the incumbent is a fully-loaded foreign
        # object (non-dual loader, not initializing, not this frame),
        # adopt it as the single completed object instead of
        # executing a second copy.  Bounded poll covers the in-flight
        # case; same-thread incumbents are skipped (circular import
        # semantics own that path).
        for _poll in range(2000):
            _inc = sys.modules.get(alias) or sys.modules.get(canonical)
            if _inc is None or _inc is module:
                break
            _inc_spec = getattr(_inc, '__spec__', None)
            if _inc_spec is not None and getattr(_inc_spec, '_initializing', False):
                with _OWNERS_LOCK:
                    _done = _COMPLETED.get(canonical)
                    _entry = _OWNERS.get(canonical)
                if _done is not None or _entry is not None:
                    break
                threading.Event().wait(0.001)
                continue
            _inc_loader = getattr(_inc, '__loader__', None)
            if _inc_loader is None or isinstance(_inc_loader, _DualNameLoader):
                break
            with _OWNERS_LOCK:
                if _COMPLETED.get(canonical) is None and canonical not in _OWNERS:
                    _COMPLETED[canonical] = _inc
            with _OWNERS_LOCK:
                _done = _COMPLETED.get(canonical)
            if _done is _inc:
                self._adopt(_inc)
                return self
            break
        while True:
            # Completed already?  Adopt the single published object.
            # (Reload of the same object is excluded: `done is module`.)
            # Capture done/entry/event and decide under _OWNERS_LOCK,
            # then EXIT the with-block before any wait (see waiter
            # block below): holding the registry lock while waiting
            # deadlocks the owner, which needs the same lock in
            # _set_owner_module/__exit__.
            wait_event = None
            with _OWNERS_LOCK:
                done = _COMPLETED.get(canonical)
                entry = _OWNERS.get(canonical)
                live_other = entry is not None and entry[0] != ident
                if done is not None and done is not module and not live_other:
                    self._adopt(done)
                    return self
                if entry is not None:
                    owner_ident, event, owner_module = entry
                    if owner_ident == ident:
                        # Same-thread circular re-entry (either spelling)
                        # while this thread is executing the module
                        # further up the stack.  Return the executing
                        # object as-is; the outer frame owns completion.
                        # Register the requested spelling at it so
                        # convergence holds after execution finishes.
                        source = owner_module if owner_module is not None else module
                        sys.modules[self.requested] = source
                        self._adopt_target = source
                        return self
                    wait_event = event
                elif entry is None:
                    # No owner and nothing completed: claim atomically
                        # under the registry lock so two threads can never
                        # both win.  The completed check above ran in the
                        # same critical section, so the claim cannot
                        # straddle a concurrent publish+release.
                        # O2b claim (step 1): record the slot atomically
                        # under _OWNERS_LOCK, but do NOT publish
                        # sys.modules[canonical] yet.  CPython's
                        # _load_unlocked pre-publishes the REQUESTED
                        # spelling; mirroring the proven model, undo
                        # exactly that one key when it IS canonical so
                        # no importer can fast-path to the partial module
                        # during the paired-acquire window.  Alias-first:
                        # sys.modules[alias] stays (CPython's entry, kept
                        # per the loader's asymmetric deferral) and
                        # canonical stays absent until step (3).
                        self._event = threading.Event()
                        _OWNERS[canonical] = (ident, self._event, module)
                        if sys.modules.get(canonical) is module:
                            del sys.modules[canonical]
            # O2b steps (2)-(3): owner-elect path, outside _OWNERS_LOCK.
            # Runs only when this iteration claimed the slot (the
            # adopt/self/wait decisions above returned or set
            # wait_event inside the lock).
            if wait_event is None and self._event is not None:
                self._owns = True
                self.should_execute = True
                _paired_name = (alias if self.requested == canonical
                                else canonical)
                # Unpublish this frame under the requested spelling for
                # the paired-acquire window (mirrors the waiter fix):
                # _load_unlocked pre-registered it, and blocked behind
                # our own name lock, a same-spelling importer's
                # post-lock re-check would return this fresh frame
                # before we execute. Restore at publish below.
                _claim_stashed = None
                if self.requested != canonical and sys.modules.get(self.requested) is module:
                    del sys.modules[self.requested]
                    _claim_stashed = module
                try:
                    # Eager-parent thread: never BLOCK on the paired
                    # lock.  The holder is a child claimant parked in
                    # find_spec/_await_parent_load (locks released) or
                    # queued on _EXEC_LOCK (requested locks released) --
                    # but its outer _ModuleLockManager frame still
                    # counts as owner until it re-acquires, and its
                    # eventual restore can race this acquire; a plain
                    # blocking acquire here wedges invisibly (the
                    # claimant is on a private Event, not in
                    # _blocking_on).  The paired lock is only a
                    # cross-spelling fast-path guard; during the eager
                    # load _EXEC_LOCK serializes execution, so
                    # degrading to [] (existing proven semantics)
                    # is safe and keeps the eager path lock-free.
                    _is_eager = (
                        _PARENT_IN_PROGRESS_THREAD == ident
                        or _in_child_frame(ident)
                        or self._exec_held)
                    _paired_lock = _import_bootstrap._get_module_lock(_paired_name)
                    if (_is_eager and (not getattr(_ADMITTED, 'active', False)
                                       or _paired_lock.owner not in (None, ident))):
                        # Degrade to no paired lock at all (existing
                        # proven semantics): even a non-blocking try
                        # here would seize the lock a claimant is
                        # about to restore, wedging its _restore_lock
                        # while it holds the canonical lock the
                        # claimant behind it needs.
                        self._cp_locks = []
                    else:
                        self._cp_locks = _acquire_paired_lock(_paired_name)
                    # Step (3): revalidate the slot is still ours,
                    # then publish canonical (parent attr + executing
                    # flag) before any module code runs.
                    with _OWNERS_LOCK:
                        _slot = _OWNERS.get(canonical)
                        _mine = (_slot is not None and _slot[0] == ident
                                 and _slot[1] is self._event
                                 and _slot[2] is module)
                        if not _mine:
                            _release_import_locks(self._cp_locks)
                            self._cp_locks = []
                            raise _ClaimLost()
                        sys.modules[canonical] = module
                        if _claim_stashed is not None:
                            sys.modules[self.requested] = _claim_stashed
                        module.__dict__['_nyvora_cron_executing'] = True
                except _ClaimLost:
                    # Slot replaced/cleared during the acquire window:
                    # abandon ownership and loop to re-decide (adopt,
                    # self, wait, or retry-claim) -- never execute.
                    self._owns = False
                    self.should_execute = False
                    self._event = None
                    continue
                except BaseException:
                    # Any failure between claim and publish (incl. a
                    # _DeadlockError escaping the paired acquire if
                    # the helper's degrade ever changes): pop our slot
                    # if still ours, wake waiters, release any paired
                    # lock held, then propagate.  Mirrors the proven
                    # model's failure cleanup.
                    _release_ownsership(canonical, ident, self._event)
                    if self._event is not None:
                        self._event.set()
                    _release_import_locks(self._cp_locks)
                    self._cp_locks = []
                    self._owns = False
                    self.should_execute = False
                    self._event = None
                    raise
                return self
            # Another thread owns execution (wait_event captured
            # above under _OWNERS_LOCK; every other branch returned
            # inside the lock).  Wait on the owner's private Event
            # holding NO persistence lock, then loop and re-decide
            # under a fresh _OWNERS_LOCK acquisition -- never trust
            # the stale refs captured before the wait: the slot may
            # now be completed (adopt), cleared after failure
            # (__exit__ failure branch clears, then sets the event;
            # loop may claim and retry), or replaced by a new owner
            # with a new event (wait on that new event -- do not
            # spin-claim).
            #
            # Invariant making one unbounded Event.wait() correct:
            # __exit__ sets the owner's event on EVERY exit path
            # (success publishes _COMPLETED and pops the slot, then
            # sets the event; failure forgets/clears, then sets it),
            # so the wait-for graph is acyclic and no polling slices
            # or deadlines are needed.
            # Release our own requested-spelling CPython lock for
            # the wait: the owner (other spelling) needs exactly
            # that lock as its paired lock, and holding it while
            # blocked on a private Event (invisible to CPython's
            # deadlock detector) inverts the order and hangs.
            # Restored ONCE after waking (see _restore_lock).
            if wait_event is None:
                continue
            # Unpublish our fresh frame object under the requested
            # spelling while we wait, then restore it afterwards.
            # _load_unlocked pre-registers sys.modules[requested] =
            # module before exec_module; releasing the name lock for
            # the wait (below) lets queued same-spelling importers
            # pass _find_and_load's post-lock re-check and return this
            # never-executed fresh object (the split-return race).
            # Removing it (only while it still points at our frame)
            # forces those importers into _find_and_load_unlocked,
            # where they reach this loader and wait/adopt properly.
            _released, _stashed = _release_all_my_cron_locks(self.requested, module)
            try:
                wait_event.wait()
            finally:
                for _lk in _released:
                    _restore_lock(_lk)
                if _stashed is not None and self.requested not in sys.modules:
                    sys.modules[self.requested] = _stashed
            continue
    def __exit__(self, exc_type, exc, tb):
        if not self._owns:
            # Relay a completed natural parent (see _await_parent_load):
            # this non-owner child just adopted/executed as an eager
            # child of a natural parent load; relaying here (guarded,
            # O(1)) publishes both spellings before the loader returns.
            try:
                with _PARENT_LOCK:
                    if _parent_ready_locked():
                        _mark_parent_ready_locked()
                _PARENT_EVENT.set()
            except Exception:
                pass
            if self._exec_held:
                self._exec_held = False
                _EXEC_LOCK.release()
            return False
        if exc_type is not None:
            _forget_failed(self.canonical, self.alias, self.module)
            _release_ownsership(self.canonical, threading.get_ident(), self._event)
        else:
            # Publish completion and release the slot atomically under
            # the registry lock, then signal waiters.  The paired
            # spelling is registered here -- before completion is
            # published -- so no thread can observe the alias entry
            # pointing at a half-built module, and late arrivals adopt
            # via _COMPLETED rather than re-executing.
            sys.modules[self.alias] = self.module
            sys.modules[self.canonical] = self.module
            _publish_parent_attr(self.canonical, self.module)
            _publish_parent_attr(self.alias, self.module)
            with _OWNERS_LOCK:
                self.module.__dict__['_nyvora_cron_loaded'] = True
                _COMPLETED[self.canonical] = self.module
                entry = _OWNERS.get(self.canonical)
                if (entry is not None and entry[0] == threading.get_ident()
                        and entry[1] is self._event):
                    _OWNERS.pop(self.canonical, None)
        self.module.__dict__.pop('_nyvora_cron_executing', None)
        self.module.__dict__.pop('_nyvora_cron_owner', None)
        if self._event is not None:
            self._event.set()
        # Paired locks released exactly once, after completion publish
        # + event.set() (success) or after failure cleanup (failure
        # branch flows here too).  _cp_locks cleared so a second call
        # cannot double-release.
        _held, self._cp_locks = self._cp_locks, []
        _release_import_locks(_held)
        # Relay a completed natural parent (see _await_parent_load):
        # owner path mirror of the non-owner relay above.
        try:
            with _PARENT_LOCK:
                if _parent_ready_locked():
                    _mark_parent_ready_locked()
            _PARENT_EVENT.set()
        except Exception:
            pass
        if self._exec_held:
            self._exec_held = False
            _EXEC_LOCK.release()
        return False



class _DualNameLoader:
    """Execute the native source exactly once, under the requested name.

    Ownership stays with whichever spelling importlib is loading: the
    spec object CPython created (with ``_initializing`` set on it) is
    mutated in place to point at the native origin/loader, never swapped.
    The paired name is registered before execution so same-thread
    circular imports through either spelling return this object.
    """

    def __init__(self, canonical, native_spec):
        self.canonical = canonical
        self.alias = 'nyvora.' + canonical
        self.native_spec = native_spec
        self.native_loader = native_spec.loader

    def create_module(self, spec):
        create = getattr(self.native_loader, 'create_module', None)
        if create is None:
            return None
        return create(spec)

    def get_code(self, fullname):
        if fullname in (self.canonical, self.alias):
            return self.native_loader.get_code(self.canonical)
        raise ImportError(f"loader for {self.canonical} cannot handle {fullname}")

    def is_package(self, fullname):
        if fullname in (self.canonical, self.alias):
            return self.native_spec.submodule_search_locations is not None
        return False

    def exec_module(self, module):
        canonical = self.canonical
        alias = self.alias
        requested = module.__name__
        # The legacy spelling is the canonical name; warn once per process.
        if requested == canonical:
            _warn_legacy(canonical)
        with _Execution(module, canonical, alias, requested) as execution:
            if not execution.should_execute:
                # F2 returned-id fix: CPython's _load_unlocked ends with
                # `module = sys.modules.pop(spec.name)` and returns THAT
                # object as this import's result.  A concurrent publish /
                # waiter-restore race can leave this frame's fresh object
                # under `requested`, splitting returned ids (distinct=2)
                # even though sys.modules finally converges.  Republish
                # the completed object under the requested spelling right
                # before returning so the pop retrieves the one object.
                # (_COMPLETED is set by the owner under _OWNERS_LOCK
                # before its event; read under the same lock.)
                with _OWNERS_LOCK:
                    completed = _COMPLETED.get(canonical)
                if completed is not None:
                    sys.modules[requested] = completed
                return
            # ``importlib.reload`` reuses the existing module and calls
            # this loader again with the existing name.  Reload is an
            # explicit request to execute again; the module already
            # carries the loaded flag, but ownership was released, so
            # claiming succeeded above and we simply re-run the source.
            spec = module.__spec__
            native = self.native_spec
            # Mutate the *requested* spec in place to the native source.
            # The object identity of the spec must be preserved: CPython
            # tracks _initializing on it, and same-spelling concurrent
            # importers wait on that flag.
            spec.origin = native.origin
            spec.loader = self
            spec.cached = native.cached
            spec.submodule_search_locations = native.submodule_search_locations
            spec.has_location = native.has_location
            module.__file__ = native.origin
            module.__cached__ = native.cached
            module.__loader__ = self
            module.__package__ = spec.parent
            if native.submodule_search_locations is not None:
                module.__path__ = list(native.submodule_search_locations)

            # Register ONLY the requested spelling before execution.
            # Registering the paired spelling now (earlier design)
            # let CPython's sys.modules fast path hand this partial
            # module to a concurrent importer by that spelling,
            # bypassing this loader entirely -- the surviving BCI
            # failure.  With only the requested spelling present, a
            # cross-thread paired importer misses sys.modules, reaches
            # _CronFinder + this loader, claims 'wait', and
            # blocks on the owner event until completion.  A
            # SAME-thread cross-spelling import goes through the
            # 'self' branch of _Execution, which re-points
            # sys.modules[requested] at this executing object, so
            # legitimate in-body imports (persistence_assembly ->
            # persistence and back) still converge.  The paired
            # spelling is registered right after successful execution
            # below, before _Execution publishes completion, so no
            # thread can observe it half-built.
            paired = alias if requested == canonical else canonical
            # Never DELETE the paired entry: when the request is by the
            # alias, the canonical entry may legitimately hold this same
            # module (CPython put it there under the canonical name for
            # nested imports, and dataclasses resolves
            # sys.modules[cls.__module__] during execution -- deleting
            # it breaks every dataclass in the tree).  The deferred
            # registration is therefore asymmetric: it only *withholds
            # adding* the paired entry when the request is canonical
            # (the alias entry did not exist yet and adding it early
            # is what let the fast path bypass this loader).  When the
            # request is by the alias, an existing canonical entry is
            # left untouched and the alias entry (already placed by
            # CPython for this request) is simply kept; cross-thread
            # canonical importers are then kept safe by the paired
            # CPython lock taken in _claim, not by hiding.
            # Pin ONLY the canonical spelling at this object for the
            # whole execution; the alias entry is published only after
            # successful execution (below, before completion is
            # published).  Why: CPython's fast path serves any
            # sys.modules entry directly to a concurrent importer by
            # that spelling, bypassing this loader -- publishing the
            # alias early is what let cross-thread alias importers
            # read this module half-built (minimal reproducer:
            # concurrent canonical+alias import of
            # persistence.core.errors returned ok/partial).  Pinning
            # the canonical entry is still required: code executing
            # under the canonical name (dataclasses resolving
            # sys.modules[cls.__module__]) needs it present while it
            # runs.  A concurrent canonical importer is kept safe by
            # the paired CPython lock from _claim (canonical lock held
            # by the owner when requested is canonical; alias lock held
            # by this thread's outer frame when requested is alias --
            # in both cases the lock path blocks until completion).
            # A same-thread cross-spelling import reaches the 'self'
            # branch, which re-points sys.modules[requested] here.
            # Never delete an existing entry: _find_and_load_unlocked
            # reads sys.modules[parent] directly and a deleted parent
            # entry raises KeyError: 'nyvora.persistence' (seen in BCI
            # traces).  The alias entry, if CPython already placed it
            # for this request, is simply kept; the paired CPython lock
            # taken in _claim is what blocks concurrent importers by
            # that spelling until completion.  When the alias entry
            # does not exist yet (canonical-first request), it is
            # withheld here and published after execution below.
            if sys.modules.get(alias) is not module:
                sys.modules.pop(alias, None)
            sys.modules[canonical] = module
            module.__dict__['_nyvora_cron_executing'] = True
            module.__dict__['_nyvora_cron_owner'] = threading.get_ident()
            _set_owner_module(canonical, module)
            # SourceFileLoader.exec_module checks module.__name__ against
            # its own cached loader name (canonical).  When the requested
            # spelling is the alias we must present the canonical name for
            # the duration of execution, then restore the requested
            # spelling.
            previous_name = module.__name__
            module.__name__ = canonical
            try:
                self.native_loader.exec_module(module)
            finally:
                module.__name__ = previous_name


def _dual_spec(requested, canonical):
    native = _native_spec(canonical)
    if native is None or native.loader is None:
        return None
    spec = spec_from_file_location(
        requested,
        native.origin,
        loader=_DualNameLoader(canonical, native),
        submodule_search_locations=native.submodule_search_locations,
    )
    spec.origin = native.origin
    spec.cached = native.cached
    spec.submodule_search_locations = native.submodule_search_locations
    spec.has_location = native.has_location
    spec.loaders = (spec.loader,)
    return spec


# --- Canonical-parent serialization gate (cron-only) ---------------------
# INVARIANT: no thread claims or executes a claimed child (cron.* /
# nyvora.cron.*) until the legacy `cron` package has finished executing
# exactly once, as ONE module object published under BOTH spellings.
# Either this process observed an already-complete `cron` parent, or a
# single elected gate owner loaded it through normal import machinery
# (importlib.import_module('cron')) here.  Both bare spellings
# ('cron', 'nyvora.cron') are claimed by _CronFinder and routed through
# _ParentCronLoader, which executes the legacy origin once and
# publishes the single object under both names; a later import by the
# other spelling adopts the completed object and never re-executes.
#
# Why the parent must finish first: legacy cron/__init__.py eagerly pulls
# cron.jobs (`create_job` ...) and cron.scheduler (`tick`), whose bodies
# cycle (scheduler -> fire_claim_loss -> cron.cancellation).  Serializing
# the parent collapse removes the whole class of cross-thread
# child/cycle inversion; within a single thread (gate owner re-entering
# during its own parent load) _Execution 'self' already converges
# circular imports.
#
# SINGLE-POINT ELECTION (replaces the per-election fresh-Event design,
# whose orphaned-event race hung waiters deterministically at N=2: a
# waiter captured election E1, a later election published E2, completion
# signalled E2 only, and the E1 waiter never woke):
# * _PARENT_EVENT is created ONCE at module import and NEVER replaced
#   or cleared.  It is set when the gate first reaches a terminal state
#   ('ready', or 'failed'); waiters therefore always wake on the same
#   object whatever election they observed.
# * _PARENT_STATE in {'idle','loading','ready','failed'} plus
#   _PARENT_OWNER and the failure streak are guarded by _PARENT_LOCK, a
#   plain Lock held ONLY for O(1) state operations -- never across
#   Event.wait() or import_module().
# * Election happens under _PARENT_LOCK: 'idle' (or a first 'failed')
#   elects exactly one owner; the owner loads OUTSIDE the lock and, on
#   finish, publishes the terminal state under the lock BEFORE
#   _PARENT_EVENT.set(), so woken waiters always read a visible state.
# * Waiters capture nothing per-election: they release both spellings'
#   CPython locks (and unpublish their frame), wait on the permanent
#   event, restore, and RE-READ the state under _PARENT_LOCK.  On
#   'failed' exactly one waiter wins re-election; if the parent load
#   has failed twice consecutively the stored error is propagated --
#   never silently swallowed, never a third blind retry loop.
# * After a failure the permanent event stays set, so waiters of a
#   second election wake instantly and re-read state; a 1ms pacing wait
#   (inside the locks-released window) keeps that re-read loop from
#   busy-spinning.  Correctness comes from the state re-read, not the
#   pacing wait.
# * Same-thread parent-loader skip: _PARENT_IN_PROGRESS_THREAD is set
#   by _ParentCronLoader.exec_module for the whole legacy __init__
#   execution; the leader thread's nested child imports (and this
#   thread's own claimed-child frames, _CURRENT_CHILDREN) pass the
#   gate immediately.  The leader sets the marker BEFORE calling
#   import_module('cron'), so when that call re-enters the finder the
#   finder hands out the parent spec, the loader execs, and eager
#   child imports see the marker and skip -- no recursive deadlock.
_PARENT_LOCK = threading.Lock()
_PARENT_EVENT = threading.Event()
# Set by the gate owner after it has restored its OWN temporarily
# released locks.  Waiters wait for this before restoring theirs:
# both released the SAME alias lock for different frames, and if a
# waiter restores first it steals the count the owner's outer frame
# is about to release (RuntimeError: cannot release).  Owner-first
# restore makes counts balance deterministically.
_PARENT_RESTORED_EVENT = threading.Event()
# Serializes _wait_permanent_event restores: only credited waiters
# restore their released locks; others skip (outer release becomes
# the no-op guard-rail).  Owner adds credit when it restores.
_RESTORE_LOCK = threading.Lock()
_PARENT_STATE = 'idle'
_PARENT_OWNER = None
_PARENT_FAIL_EXC = None
_PARENT_FAIL_STREAK = 0
# Thread that CPython's own machinery is currently loading the legacy
# `cron` package on (set by _ParentCronLoader.exec_module).  That
# thread IS the natural parent owner; children on it must proceed
# (same-thread eager cycle).
_PARENT_IN_PROGRESS_THREAD = None
# idents of threads currently inside _Execution.__enter__ for a
# claimed child (registered at gate entry, removed at gate exit).
# When such a thread is found INSIDE `_await_parent_load`, the outer
# child frame's thread is executing the eager parent load nested in
# that child -- a same-stack re-entry that must not wait on a gate
# event the outer frame would eventually signal.
_CURRENT_CHILDREN = {}
_CURRENT_CHILDREN_LOCK = threading.Lock()


def _register_child_frame():
    ident = threading.get_ident()
    with _CURRENT_CHILDREN_LOCK:
        _CURRENT_CHILDREN[ident] = _CURRENT_CHILDREN.get(ident, 0) + 1


def _unregister_child_frame():
    ident = threading.get_ident()
    with _CURRENT_CHILDREN_LOCK:
        count = _CURRENT_CHILDREN.get(ident, 0)
        if count <= 1:
            _CURRENT_CHILDREN.pop(ident, None)
        else:
            _CURRENT_CHILDREN[ident] = count - 1


def _in_child_frame(ident):
    with _CURRENT_CHILDREN_LOCK:
        return _CURRENT_CHILDREN.get(ident, 0) > 0


def _parent_ready_locked():
    """True if a completed legacy `cron` parent is already published.

    Caller holds _PARENT_LOCK.  Side effect (adoption): publishes the
    completed object under 'nyvora.cron' too, so a bare-alias import
    can never fall through to the native stub and split identity.
    """
    parent = sys.modules.get('cron')
    if parent is None:
        return False
    spec = getattr(parent, '__spec__', None)
    if spec is None or getattr(spec, '_initializing', False):
        return False
    # Not-yet-executed parent marker: a pre-finder natural `cron` load
    # pre-publishes the parent object (init attrs, _initializing=False
    # once exec starts?) BEFORE its eager __init__ body runs, so
    # spec state alone cannot distinguish "fully executed" from
    # "publishing now, body pending".  Treat a parent WITHOUT the
    # eager `tick` attribute yet as NOT ready -- the gate must elect /
    # wait for the full execution, whose completion rebinds tick.
    # (legacy_first sequential probe: this false-ready published the
    # half-built parent under 'nyvora.cron' and split identity.)
    if not _parent_body_done(parent):
        return False
    if sys.modules.get('nyvora.cron') is not parent:
        sys.modules['nyvora.cron'] = parent
        _publish_parent_attr('nyvora.cron', parent)
    # RELAY COMPLETION (natural-load path): a pre-finder natural `cron`
    # load executes through SourceFileLoader (no _ParentCronLoader),
    # so neither create/exec relay ever runs; without this the alias
    # spelling falls through PathFinder to a SECOND parent object
    # (proven: LOAD cron loader=SourceFileLoader, then a second LOAD
    # cron for 'nyvora.cron' with fresh id).  Rebind tick/create_job
    # from the canonical children here too (guarded, identity-only)
    # and prepend the native dir so parent-relative child resolution
    # converges on the single native origin.
    _sched = sys.modules.get('cron.scheduler')
    if _sched is not None and hasattr(_sched, 'tick') and getattr(parent, 'tick', None) is not _sched.tick:
        try:
            parent.tick = _sched.tick
        except Exception:
            pass
    _jobsmod = sys.modules.get('cron.jobs')
    if _jobsmod is not None and hasattr(_jobsmod, 'create_job') and getattr(parent, 'create_job', None) is not _jobsmod.create_job:
        try:
            parent.create_job = _jobsmod.create_job
        except Exception:
            pass
    _nat = str(_NATIVE)
    _cur = getattr(parent, '__path__', None)
    if _cur is None:
        try:
            parent.__path__ = [_nat]
        except Exception:
            pass
    elif _nat not in [str(p) for p in _cur]:
        try:
            parent.__path__ = [_nat, *_cur]
        except Exception:
            pass
    return True


def _mark_parent_ready_locked():
    """Transition to 'ready'.  Caller holds _PARENT_LOCK and sets
    _PARENT_EVENT after releasing it, so the terminal state is always
    visible before any waiter wakes."""
    global _PARENT_STATE, _PARENT_OWNER, _PARENT_FAIL_EXC, _PARENT_FAIL_STREAK
    _PARENT_STATE = 'ready'
    _PARENT_OWNER = None
    _PARENT_FAIL_EXC = None
    _PARENT_FAIL_STREAK = 0


def _elect_locked(ident):
    """Elect *ident* as gate owner.  Caller holds _PARENT_LOCK and has
    already decided the state ('idle', or first 'failed') allows it.
    The failure streak is deliberately preserved: it counts
    CONSECUTIVE failures and is reset only by a successful load."""
    global _PARENT_STATE, _PARENT_OWNER, _PARENT_FAIL_EXC
    _PARENT_STATE = 'loading'
    _PARENT_OWNER = ident
    _PARENT_FAIL_EXC = None


def _complete_parent_load(owner, failed, exc=None):
    """Publish a terminal gate state under _PARENT_LOCK, then set the
    permanent event (state visible BEFORE any waiter wakes).

    Guarded so a stale or natural-loader completion never clobbers a
    newer election: a failure only lands if this thread still owns the
    'loading' state; a success only lands unless another thread
    currently owns 'loading' (that owner -- typically blocked inside
    import_module('cron') on this very load -- completes the election
    as soon as CPython returns it).  _PARENT_EVENT is set
    unconditionally afterwards: it is permanent, so a spurious set
    just makes waiters re-read the state and re-decide.
    """
    global _PARENT_STATE, _PARENT_OWNER, _PARENT_FAIL_EXC, _PARENT_FAIL_STREAK
    with _PARENT_LOCK:
        if failed:
            if _PARENT_STATE == 'loading' and _PARENT_OWNER == owner:
                _PARENT_STATE = 'failed'
                _PARENT_OWNER = None
                _PARENT_FAIL_EXC = exc
                _PARENT_FAIL_STREAK += 1
        elif _PARENT_STATE == 'ready':
            pass
        elif _PARENT_STATE == 'loading' and _PARENT_OWNER != owner:
            pass
        elif _PARENT_OWNER == owner or _parent_ready_locked():
            _mark_parent_ready_locked()
    _PARENT_EVENT.set()


def _restore_parent_in_progress(ident, prev):
    """Clear the parent-owner marker on loader exit (identity-guarded)."""
    global _PARENT_IN_PROGRESS_THREAD
    with _PARENT_LOCK:
        if _PARENT_IN_PROGRESS_THREAD == ident:
            _PARENT_IN_PROGRESS_THREAD = prev


def _raise_parent_failure():
    """Propagate the stored parent-load error (never swallowed)."""
    with _PARENT_LOCK:
        exc = _PARENT_FAIL_EXC
    if exc is not None:
        raise exc
    raise RuntimeError('legacy cron parent load failed')


def _release_all_my_cron_locks(requested, module=None):
    """Temporarily release EVERY cron lock this thread holds + unpublish frame.

    _release_both_spellings only frees the requested child's two
    spellings; a queued/gated thread may also hold SIBLING child locks
    via nested import frames (e.g. scheduler body importing
    cancellation) and the `cron` parent lock.  The parent loader /
    gate owner / exec holder on another thread needs exactly those
    locks to proceed, and CPython's deadlock detector cannot see a
    thread parked on a plain Event/RLock -- it kills an innocent
    acquirer with _DeadlockError (proven mixed N=10: parent thread
    blocked at cron/__init__ line 9 acquiring cron.worker_bootstrap
    held by a queued claimant; detector fired).  Freeing all of this
    thread's cron locks (restored by the caller, count-balanced)
    removes the inversion: no thread ever parks holding a cron lock
    another thread needs.  Returns (released_locks, stashed_frame).
    """
    _stashed = None
    if module is not None and sys.modules.get(requested) is module:
        del sys.modules[requested]
        _stashed = module
    released = []
    try:
        from importlib import _bootstrap as _cpall
        _identv = threading.get_ident()
        for _nm in list(sys.modules.keys()):
            if _nm == 'cron' or _nm.startswith('cron.') or _nm.startswith('nyvora.cron'):
                try:
                    _lk = _cpall._get_module_lock(_nm)
                    if getattr(_lk, 'owner', None) == _identv and _lk not in released:
                        _note_lock_release(_lk)
                        _lk.release()
                        released.append(_lk)
                except Exception:
                    pass
    except Exception:
        pass
    # Also the requested pair even if absent from sys.modules snapshot.
    for _lk in _release_both_spellings(requested):
        if _lk not in released:
            released.append(_lk)
    return released, _stashed


def _release_both_spellings(requested):
    """Temporarily release this thread's CPython locks for both
    spellings of *requested*; returns the released lock objects.

    The parent loader's eager children need the canonical child lock
    AND (via the O2b paired acquire) the alias lock a waiter may hold
    as its requested spelling; releasing only one still cycles.
    """
    canonical, alias = _pair(requested)
    released = []
    seen = set()
    for name in (canonical, alias):
        if name in seen:
            continue
        seen.add(name)
        lock = _temporarily_release_lock(name)
        if lock is not None:
            released.append(lock)
    return released


def _wait_permanent_event(module, requested):
    """Block on the permanent gate event with locks released, restore after.

    Unpublish our fresh frame under the requested spelling while we
    wait (mirrors the _Execution waiter discipline) so queued
    same-spelling importers cannot fast-path to a never-executed
    object; temporarily release both spellings' CPython locks so the
    parent owner can take them; wait; then restore lock + frame.
    Correctness is the caller's post-wake state re-read under
    _PARENT_LOCK; the optional 1ms pacing wait (only when the event
    was already set -- a later election after a failure) merely keeps
    that re-read loop from busy-spinning.
    """
    _released, _stashed = _release_all_my_cron_locks(requested, module)

    _already_set = _PARENT_EVENT.is_set()
    try:
        # Bounded wait + exec-lock yield (proven mixed N=10): a
        # waiter here holds _EXEC_LOCK (acquired in
        # _Execution.__enter__ before the gate) while the elected
        # parent loader thread blocks acquiring _EXEC_LOCK in
        # _ParentCronLoader.exec_module BEFORE it can execute the
        # body that sets this event -- an unbounded wait deadlocks.
        # Poll in bounded slices; when the parent-owner marker names
        # ANOTHER thread (the loader is alive and needs the lock),
        # drop our _EXEC_LOCK count for one slice so it can proceed,
        # then re-acquire.  The parent loader's own finally releases
        # its hold and sets the event; we then restore normally.
        # Same-thread / no-owner cases never yield.
        _yielded = False
        while not _PARENT_EVENT.is_set():
            _owner_thread = _PARENT_IN_PROGRESS_THREAD
            _me = threading.get_ident()
            _should_yield = (
                _owner_thread is not None and _owner_thread != _me
                and getattr(_EXEC_LOCK, '_owner', None) == _me)
            if _should_yield:
                try:
                    _EXEC_LOCK.release()
                    _yielded = True
                    threading.Event().wait(0.005)
                finally:
                    _EXEC_LOCK.acquire()
                    _yielded = False
            else:
                threading.Event().wait(0.005)
            if _PARENT_EVENT.is_set():
                break
        if _already_set:
            threading.Event().wait(0.001)
    finally:
        # Wait for the elected owner to restore its own released
        # locks first (owner-first), then restore ours with the
        # bounded non-blocking retry (_restore_lock per lock; the
        # former ordered-retry helper was dead code and removed).
        # Every thread that released restores exactly its own count;
        # the retry yields instead of parking, so the owner's
        # restore and ours cannot wedge each other.
        if _released:
            # Owner-exact credit rule (see _restore_lock): restore
            # immediately with our own credit; do NOT wait for the
            # owner-first event -- that wait parked woken waiters
            # holding _EXEC_LOCK (proven mixed hangs), and the
            # credit gate now makes owner-first ordering unnecessary:
            # only the credited thread can take the freed lock, so
            # restore order between owner and waiters cannot steal
            # counts.  Canonical-first order is irrelevant once each
            # thread holds exactly its own credit per lock object.
            for _lk in _released:
                _restore_lock(_lk)
        if _stashed is not None and requested not in sys.modules:
            sys.modules[requested] = _stashed


def _await_parent_load(requested, module):
    """Enforce the canonical-parent invariant before child execution.

    * Fast path: gate state 'ready' (or a completed parent observed in
      sys.modules and adopted here) -> no-op; no locks held.
    * Same-thread skips: this thread is loading the parent on its own
      stack (_PARENT_IN_PROGRESS_THREAD / gate owner / an active
      claimed-child frame further up) -> no-op; its eager nested
      imports must proceed and converge via _Execution 'self'.  A
      pre-finder natural `cron` load on this thread (no
      _ParentCronLoader wrapper) is recognised via CPython's `cron`
      module-lock owner the same way.
    * Otherwise single-point election under _PARENT_LOCK (see section
      header): the owner loads `cron` via import_module OUTSIDE the
      lock; waiters block on the permanent event with both spellings'
      locks released, then re-read state.  A first failure elects
      exactly one re-loader; a second consecutive failure propagates
      the stored error.
    """
    ident = threading.get_ident()
    be_ready = False
    # NATURAL-LOAD RELAY (unconditional, O(1)): if a pre-finder natural
    # `cron` load completed on ANY thread, the gate may still be 'idle'
    # with the event spuriously set (proven: STATE idle, sysny None
    # after 'cron.scheduler' -- every child gate took a same-thread /
    # early path that never relayed).  Relay here, before any fast
    # path, so the alias spelling is published the moment the finder
    # exists.  Idempotent; guarded by tick+_initializing inside
    # _parent_ready_locked, so a half-built parent is never relayed.
    try:
        with _PARENT_LOCK:
            if _parent_ready_locked():
                _mark_parent_ready_locked()
                be_ready = True
    except Exception:
        pass
    if be_ready:
        _PARENT_EVENT.set()
        return
    with _PARENT_LOCK:
        if _PARENT_STATE == 'ready':
            # Even when ready, run the relay check (O(1)): a natural
            # pre-finder load may have completed WITHOUT the gate ever
            # observing it (state set 'ready' by an early _complete_*'
            # path or a prior election), leaving 'nyvora.cron'
            # unpublished.  _parent_ready_locked's relay is idempotent.
            _parent_ready_locked()
            return
        if _parent_ready_locked():
            _mark_parent_ready_locked()
            be_ready = True
        elif _PARENT_IN_PROGRESS_THREAD == ident:
            return
        elif _PARENT_STATE == 'loading' and _PARENT_OWNER == ident:
            return
    if be_ready:
        _PARENT_EVENT.set()
        return
    # NATURAL-LOAD SKIP must precede the election loop: this thread
    # loading `cron` naturally (pre-finder) that reaches a child gate
    # would otherwise elect/wait on an event only it can set (proven
    # stall via worker_bootstrap shim -> Event.wait).  Check FIRST.
    try:
        from importlib import _bootstrap as _cp0
        _nl = _cp0._get_module_lock('cron')
        if getattr(_nl, 'owner', None) == ident:
            # Lock ownership alone suffices (proven: the natural
            # spec's _initializing is False during its eager body --
            # CPython clears it in _load_unlocked's finally BEFORE
            # returning to the eager imports? no: it is set True
            # before exec and cleared after; observed False here
            # because this spec object is NOT the one being loaded
            # (the shim's parent spec differs).  Ownership is the
            # reliable same-thread signal.)
            return
    except Exception:
        pass
    try:
        from importlib import _bootstrap as _cp0
        _cron_lock = _cp0._get_module_lock('cron')
        if getattr(_cron_lock, 'owner', None) == ident:
            _pspec = getattr(sys.modules.get('cron'), '__spec__', None)
            if _pspec is not None and getattr(_pspec, '_initializing', False):
                # NATURAL-LOAD SKIP (no poll -- this thread IS the
                # natural loader; polling here would stall its own
                # eager body).  The both-spellings relay for a
                # natural load happens in _parent_ready_locked on the
                # NEXT gate entry after execution completes (state
                # 'ready' fast-paths, but _parent_ready_locked's relay
                # runs whenever the gate lock is taken).  Additionally,
                # relay opportunistically HERE if the parent already
                # carries `tick` (last-eager-child gate): guarded and
                # O(1), never blocks.
                _par0 = sys.modules.get('cron')
                if _par0 is not None and _parent_body_done(_par0):
                    with _PARENT_LOCK:
                        if _parent_ready_locked():
                            _mark_parent_ready_locked()
                    _PARENT_EVENT.set()
                return
    except Exception:
        pass
    if _in_child_frame(ident):
        return
    while True:
        be_ready = False
        action = None
        with _PARENT_LOCK:
            if _PARENT_STATE == 'ready':
                action = 'return'
            elif _parent_ready_locked():
                _mark_parent_ready_locked()
                be_ready = True
                action = 'return'
            elif _PARENT_IN_PROGRESS_THREAD == ident:
                action = 'return'
            elif _PARENT_STATE == 'loading' and _PARENT_OWNER == ident:
                action = 'return'
            elif _PARENT_STATE == 'idle':
                _elect_locked(ident)
                action = 'own'
            elif _PARENT_STATE == 'failed':
                if _PARENT_FAIL_STREAK >= 2:
                    action = 'raise'
                else:
                    _elect_locked(ident)
                    action = 'own'
            else:  # 'loading' by another thread
                action = 'wait'
        if be_ready:
            _PARENT_EVENT.set()
        if action == 'return':
            return
        if action == 'raise':
            _raise_parent_failure()
        if action == 'wait':
            _wait_permanent_event(module, requested)
            continue
        break  # 'own'
    # Gate owner: load the legacy parent through normal machinery,
    # OUTSIDE _PARENT_LOCK (held only for O(1) ops above).  Release
    # BOTH spellings' CPython locks for the load (extension of the
    # former requested-only release): with exec-lock-before-gate,
    # this owner holds _EXEC_LOCK while loading; the natural/eager
    # loader on ANOTHER thread needs BOTH spellings' child locks
    # (its outer frames + nested imports), and holding either
    # inverts against it (proven legacy N=2 _DeadlockError at
    # _ModuleLock('cron.jobs') acquire inside cron/__init__).
    # Release BOTH spellings of `requested` AND both spellings of
    # every cron child this thread currently holds (the eager loader
    # on another thread may need ANY of them -- proven: gate owner
    # for cron.jobs held cron.jobs:x1 while the natural loader
    # blocked acquiring it; releasing only the owner's pair still
    # inverts when the owner holds a SIBLING lock via nested frames).
    _owner_released = _release_both_spellings(requested)
    try:
        from importlib import _bootstrap as _cpo
        _ident0 = threading.get_ident()
        for _nm in list(sys.modules.keys()):
            if _nm == 'cron' or _nm.startswith('cron.') or _nm.startswith('nyvora.cron'):
                try:
                    _lk = _cpo._get_module_lock(_nm)
                    if getattr(_lk, 'owner', None) == _ident0 and _lk not in _owner_released:
                        _note_lock_release(_lk)
                        _lk.release()
                        _owner_released.append(_lk)
                except Exception:
                    pass
    except Exception:
        pass
    failed = False
    failure_exc = None
    # Register as an active child frame for the eager load: the
    # natural-loader thread may differ from this elected owner (its
    # claim/fast-path gate checks must see this as the loading
    # thread), and nested eager child claims on THIS thread must
    # skip the paired acquire (see _enter_claim_loop).
    _register_child_frame()
    try:
        import importlib as _il
        _il.import_module('cron')
    except BaseException as exc:
        failed = True
        failure_exc = exc
    finally:
        _unregister_child_frame()
        # Canonical->alias restore order (see _wait_permanent_event):
        # the alias waiter restores only after this owner restored
        # canonical, so no thread blocks on the alias owner while
        # holding the canonical lock the eager loader still needs.
        for _lk in _owner_released:
            _restore_lock(_lk)
        _PARENT_RESTORED_EVENT.set()
    _complete_parent_load(ident, failed, failure_exc)
    if failed:
        raise failure_exc
    return


class _ParentCronLoader:
    """Execute the legacy `cron` package exactly once, under both spellings.

    Claimed for bare 'cron' AND 'nyvora.cron' by _CronFinder (via
    _parent_cron_find_spec), so whichever spelling loads first
    executes the legacy origin and publishes the single object under
    both names; the other spelling's later load adopts the completed
    object in create_module/exec_module and never re-executes (CPython
    treats the returned existing module as this load's module).

    The loading thread is recorded in _PARENT_IN_PROGRESS_THREAD for
    the whole eager __init__ execution (leader/natural-owner marker:
    its nested child imports skip the gate) and completion is
    published through _complete_parent_load, which sets the permanent
    _PARENT_EVENT after the terminal state is visible.  All other
    loader behaviour delegates to the inner legacy loader unchanged.
    """

    def __init__(self, inner):
        self.inner = inner
        self._existing = None

    def __getattr__(self, item):
        return getattr(self.__dict__['inner'], item)

    def _adopt_existing(self):
        """Return the already-published parent object, if any (either spelling)."""
        for name in ('cron', 'nyvora.cron'):
            module = sys.modules.get(name)
            if module is None:
                continue
            spec = getattr(module, '__spec__', None)
            if spec is not None and getattr(spec, '_initializing', False):
                # Only reachable on the loading thread itself (the
                # per-spelling CPython lock serialises cross-thread
                # loads): a same-thread circular re-entry.  Adopt the
                # in-flight object; never start a second execution.
                return module
            if _parent_body_done(module):
                return module
        return None

    def create_module(self, spec):
        existing = self._adopt_existing()
        if existing is not None:
            self._existing = existing
            # RELAY at create time (identity): CPython's module_from_spec
            # calls create_module, then _init_module_attrs(override=False)
            # on the RETURNED object, then _load_unlocked finally pops
            # sys.modules[spec.name] and returns it.  Publishing both
            # spellings HERE (not only exec_module) survives the pop:
            # the pop retrieves sys.modules[spec.name], which the relay
            # has set to the one completed object.  (Proven: relaying
            # only in exec_module left 'nyvora.cron' serving a second
            # stub object in legacy_first order.)
            sys.modules['cron'] = existing
            sys.modules['nyvora.cron'] = existing
            _publish_parent_attr('cron', existing)
            _publish_parent_attr('nyvora.cron', existing)
            return existing
        create = getattr(self.inner, 'create_module', None)
        return create(spec) if create is not None else None

    # _load_unlocked's finally sets spec._initializing=False on the spec
    # OUR finder handed out; a SourceFileLoader.exec_module call (our
    # inner delegate) must not clobber the OUTER spec's initializing
    # flag mid-flight.  Delegating exec_module wholesale to `inner`
    # (SourceFileLoader) is correct here because the inner loader reads
    # code from ITS spec (legacy origin); the outer spec mutation
    # (origin/loader/cached for the REQUESTED spelling) is done by the
    # finder spec construction.  No _get_code/get_source delegation is
    # needed beyond __getattr__ (kept for compatibility attributes).
    def get_code(self, fullname):
        return self.inner.get_code(fullname)

    def get_source(self, fullname):
        return self.inner.get_source(fullname)

    def source_to_code(self, data, path, _optimize=-1):
        return self.inner.source_to_code(data, path, _optimize)

    def exec_module(self, module):
        global _PARENT_IN_PROGRESS_THREAD
        global _PARENT_STATE, _PARENT_OWNER, _PARENT_FAIL_EXC
        # RELAY (both-spellings publication): sys.modules[spec.name] is
        # set by _load_unlocked BEFORE exec_module, but
        # _init_module_attrs(spec, module) -- called by module_from_spec
        # BEFORE that -- cannot publish the paired spelling, and the
        # _load_unlocked finally path is beyond this loader's control.
        # (Isolated legacy_first probe: relaying only in exec_module
        # was UNDONE because module_from_spec's _init_module_attrs runs
        # first and the exec_module relay raced the pop.)  Publish BOTH
        # spellings HERE, at create_module/exec_module entry, so the
        # paired spelling is never a gap.  For a fresh execution This
        # is belt-and-braces with the exec_module relay below; for an
        # adoption it is the ONLY publication (create returned the
        # completed object; _init_module_attrs override=False leaves
        # its identity intact, and the pop then retrieves it).
        _paired_parent_lock = None
        if module.__spec__.name == 'nyvora.cron':
            _paired_parent_lock = _import_bootstrap._get_module_lock('cron')
            _paired_parent_lock.acquire()
        sys.modules['cron'] = module
        if module.__spec__.name != 'cron':
            sys.modules['nyvora.cron'] = module
        if getattr(self, '_existing', None) is module:
            # Adoption: CPython returns the existing object as this
            # load's module.  Republish under both spellings and
            # restore the canonical identity _init_module_attrs may
            # have overwritten from this spelling's spec.  No
            # re-execution, no gate state change (already 'ready').
            # F2 returned-id fix: _load_unlocked pops and returns
            # sys.modules[spec.name]; republish under BOTH spellings
            # so the pop retrieves this completed object, never a
            # frame-local copy.  Tick/create_job rebind runs here too:
            # the adopted object may carry attributes bound from a
            # dict-copied adopt frame (missing/stale tick symptom).
            sys.modules['cron'] = module
            sys.modules['nyvora.cron'] = module
            _publish_parent_attr('nyvora.cron', module)
            _publish_parent_attr('cron', module)
            module.__name__ = 'cron'
            module.__package__ = ''
            subs = getattr(getattr(module, '__spec__', None),
                           'submodule_search_locations', None)
            if subs is not None and getattr(module, '__path__', None) is None:
                module.__path__ = list(subs)
            _sched = sys.modules.get('cron.scheduler')
            if _sched is not None and hasattr(_sched, 'tick'):
                module.tick = _sched.tick
            _jobsmod = sys.modules.get('cron.jobs')
            if _jobsmod is not None and hasattr(_jobsmod, 'create_job'):
                module.create_job = _jobsmod.create_job
            # NATIVE PATH for the parent package: a natural legacy load
            # leaves __path__ pointing at the LEGACY tree, so a later
            # `import nyvora.cron.scheduler` resolves through the
            # parent-relative PathFinder (which consults the parent
            # __path__ BEFORE sys.meta_path's _CronFinder? no -- through
            # _find_and_load_unlocked's parent-path search first) and
            # loads a second stub object.  Prepending the native dir
            # (mirrors _ensure_parent) makes the alias resolvable to
            # the single native origin; identity then converges.
            _nat = str(_NATIVE)
            _cur = getattr(module, '__path__', None)
            if _cur is None:
                module.__path__ = [_nat]
            elif _nat not in [str(p) for p in _cur]:
                try:
                    module.__path__ = [_nat, *_cur]
                except TypeError:
                    module.__path__ = [_nat]
            if _paired_parent_lock is not None:
                _paired_parent_lock.release()
            return
        ident = threading.get_ident()
        # EXEC-LOCK: the eager parent thread holds _EXEC_LOCK for its
        # WHOLE __init__ execution (reentrant for nested child claims
        # on this thread).  Claimant threads for different children
        # queue on _EXEC_LOCK WITHOUT holding CPython locks (they
        # temp-released their requested spelling; the paired acquire
        # happens only AFTER exec-lock acquisition in
        # _Execution.__enter__), so this thread can take any child
        # lock its eager imports need with no _blocking_on inversion
        # and no _DeadlockError.  Released in the finally below,
        # after _complete_parent_load publishes the terminal state.
        # Marker BEFORE the blocking acquire (proven mixed N=10):
        # this loader thread blocks here when a gate waiter holds
        # _EXEC_LOCK parked on _PARENT_EVENT; its nested child
        # claimants (and the audit hook / gate same-thread skips)
        # must already recognise THIS thread as the parent owner so
        # no thread ever queues waiting for a body only this thread
        # can execute.  Set under _PARENT_LOCK first, then acquire.
        with _PARENT_LOCK:
            prev = _PARENT_IN_PROGRESS_THREAD
            _PARENT_IN_PROGRESS_THREAD = ident
        _EXEC_LOCK.acquire()
        with _PARENT_LOCK:
            if _PARENT_STATE == 'idle':
                _PARENT_STATE = 'loading'
                _PARENT_OWNER = ident
                _PARENT_FAIL_EXC = None
            elif (_PARENT_STATE == 'failed' and _PARENT_FAIL_STREAK < 2
                    and _PARENT_OWNER is None):
                _PARENT_STATE = 'loading'
                _PARENT_OWNER = ident
                _PARENT_FAIL_EXC = None
        failed = False
        failure_exc = None
        inner_name = getattr(self.inner, 'name', 'cron')
        name = module.__name__
        # PRE-ACQUIRE FREE CHILD LOCKS (non-blocking, under each
        # lock's internal state lock): a rival claimant arriving
        # during eager exec blocks at its _find_and_load manager
        # acquire HOLDING NOTHING (instead of acquiring the child
        # lock then parking on the parent lock -- the proven
        # _DeadlockError cycle, unreachable by any finder/audit hook
        # because CPython imports the initializing parent before
        # _find_spec).  Busy locks are skipped (their holders are
        # already executing/queueing with releases).  Counts are
        # released in finally; same-thread eager manager acquires
        # re-enter (owner==ident) harmlessly.
        _prelocks = []
        try:
            from importlib import _bootstrap as _cpp
            for _leaf in _CORE_MODULES:
                for _nm in ('cron.' + _leaf, 'nyvora.cron.' + _leaf):
                    try:
                        _lk = _cpp._get_module_lock(_nm)
                        with _lk.lock:
                            if not _lk.count:
                                _lk.owner = ident
                                _lk.count.append(True)
                                _prelocks.append(_lk)
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            # Publish the ONE parent object under both spellings
            # BEFORE the eager __init__ runs: same-thread circular
            # imports by either spelling then converge on it, and the
            # other spelling's concurrent load blocks on its CPython
            # lock until execution finishes, then adopts above.
            sys.modules['cron'] = module
            if module.__spec__.name != 'cron':
                sys.modules['nyvora.cron'] = module
            module.__name__ = inner_name
            module.__package__ = ''
            try:
                self.inner.exec_module(module)
            finally:
                module.__name__ = name
            module.__name__ = 'cron'
            module.__package__ = ''
            # Tick/create_job identity: the eager `from cron.scheduler
            # import tick` / `from cron.jobs import create_job` may have
            # bound from a dict-copied adopt frame whose dict was later
            # replaced by the completed object's.  Rebind from the
            # canonical completed child modules NOW, while this thread
            # still holds the parent locks, so parent attributes are
            # identical to sys.modules[child].tick/create_job.
            _sched = sys.modules.get('cron.scheduler')
            if _sched is not None and hasattr(_sched, 'tick'):
                module.tick = _sched.tick
            _jobsmod = sys.modules.get('cron.jobs')
            if _jobsmod is not None and hasattr(_jobsmod, 'create_job'):
                module.create_job = _jobsmod.create_job
        except BaseException as exc:
            failed = True
            failure_exc = exc
            _forget_failed('cron', 'nyvora.cron', module)
        finally:
            _complete_parent_load(ident, failed, failure_exc)
            _restore_parent_in_progress(ident, prev)
            for _lk in reversed(_prelocks):
                try:
                    _note_lock_release(_lk)
                    _lk.release()
                except Exception:
                    pass
            _EXEC_LOCK.release()
            if _paired_parent_lock is not None:
                _paired_parent_lock.release()
        if failed:
            raise failure_exc
        _publish_parent_attr('nyvora.cron', module)


def _parent_cron_find_spec(fullname, path=None, target=None):
    """Spec for bare `cron` / `nyvora.cron` routed at the legacy origin.

    Both bare spellings are claimed here (see _CronFinder) so the
    legacy eager package executes exactly once through
    _ParentCronLoader and lands in sys.modules under BOTH names as one
    object; a load by the second spelling adopts it.  Exactly one
    thread elects itself under _PARENT_LOCK and hands out the spec;
    other threads wait on the permanent _PARENT_EVENT (locks released)
    and then adopt via the loader -- never a second eager execution.
    On a second consecutive parent failure the stored error propagates
    from the finder (visible), instead of handing out a spec that
    would re-fail opaquely or stranding waiters.  When the gate is
    already 'ready' a spec is still returned (the loader adopts);
    returning None here could let PathFinder serve the native stub
    under 'nyvora.cron' and split identity.
    """
    ident = threading.get_ident()
    while True:
        action = None
        with _PARENT_LOCK:
            if _PARENT_STATE == 'ready' or _parent_ready_locked():
                action = 'spec'  # loader adopts the completed object
            elif _PARENT_STATE == 'idle':
                _elect_locked(ident)
                action = 'spec'
            elif _PARENT_STATE == 'failed':
                if _PARENT_FAIL_STREAK >= 2:
                    action = 'raise'
                else:
                    _elect_locked(ident)
                    action = 'spec'
            elif _PARENT_OWNER == ident or _PARENT_IN_PROGRESS_THREAD == ident:
                action = 'spec'
            else:
                action = 'wait'
        if action == 'spec':
            break
        if action == 'raise':
            _raise_parent_failure()
        _wait_permanent_event(None, fullname)
    legacy = PathFinder.find_spec('cron', None)
    if legacy is None or legacy.loader is None or legacy.origin is None:
        _complete_parent_load(
            ident, True,
            ModuleNotFoundError("No module named 'cron' (legacy origin not found)"))
        return None
    wrapper = _ParentCronLoader(legacy.loader)
    spec = spec_from_file_location(
        fullname,
        legacy.origin,
        loader=wrapper,
        submodule_search_locations=list(legacy.submodule_search_locations or []),
    )
    return spec

class _CronFinder:
    @staticmethod
    def find_spec(fullname, path=None, target=None):
        # FINDER-ENTRY RELAY: a completed natural parent must be
        # published under 'nyvora.cron' BEFORE _find_spec's
        # incumbent-check (`name in sys.modules` after our spec
        # returns) can return the incumbent's foreign spec and load a
        # second object.  Relay here (O(1), guarded) on every bare-
        # spelling query.  (Proven: direct _CronFinder.find_spec
        # relayed and returned _ParentCronLoader, while the real
        # import returned the SourceFileLoader spec -- the incumbent
        # appeared during the call.)
        if fullname in ('cron', 'nyvora.cron'):
            try:
                with _PARENT_LOCK:
                    if _parent_ready_locked():
                        _mark_parent_ready_locked()
                        # READY-INCUMBENT SPEC: return the completed
                        # parent's OWN spec (name rewritten to the
                        # requested fullname) with _ParentCronLoader in
                        # ADOPT mode.  _find_spec's incumbent-check then
                        # returns THIS spec, and _load_unlocked's pop
                        # retrieves the relayed object.  A fresh spec
                        # raced the incumbent: _find_spec returned the
                        # incumbent's foreign spec (proven
                        # prespec=cron/SourceFileLoader).
                        _inc = sys.modules.get('cron')
                        _ispec = getattr(_inc, '__spec__', None) if _inc is not None else None
                        if _inc is not None and _ispec is not None:
                            _adopt_loader = _ParentCronLoader(getattr(_ispec, 'loader', None))
                            _adopt_loader._existing = _inc
                            # Rewrite the incumbent's spec IN PLACE to the
                            # requested fullname + adopt loader, so
                            # _find_spec's incumbent-check returns OUR spec
                            # (not the foreign SourceFileLoader spec) and
                            # _load_unlocked adopts instead of re-executing.
                            # _ispec is the SAME object as _inc.__spec__;
                            # mutating it is safe: _initializing stays False.
                            _ispec.name = fullname
                            _ispec.loader = _adopt_loader
                            return _ispec
                            return spec_from_file_location(
                                fullname,
                                getattr(_ispec, 'origin', None),
                                loader=_adopt_loader,
                                submodule_search_locations=list(getattr(_ispec, 'submodule_search_locations', None) or []),
                            )
                _PARENT_EVENT.set()
            except Exception:
                pass
        # BOTH bare spellings route to the parent loader (executes the
        # legacy __init__ once, publishes one object under both names).
        # Routing only 'cron' here and 'nyvora.cron' to _dual_spec let
        # a legacy-FIRST load leave 'nyvora.cron' to the native stub
        # (parent_same=False in the sequential probe: the alias object
        # kept __name__='nyvora.cron', the stub file, and no `tick`).
        if fullname in ('cron', 'nyvora.cron'):
            return _parent_cron_find_spec(fullname, path, target)
        canonical, alias = _pair(fullname)
        if not _claimed(canonical):
            return None
        if '.' in canonical:
            _ensure_parent(canonical)
        # No finder-time lock release (removed): its restore raced
        # the executor's nested manager acquires under N=10
        # serialization (count-stealing RuntimeError / stalls).
        # Parent-window cycles are covered by the parent loader's
        # pre-acquire + audit-hook top-level wait; post-finder waits
        # release both spellings in __enter__/gate/claim paths.
        return _cron_child_spec(fullname, path, target)


def _cron_child_spec(fullname, path, target):
        canonical, alias = _pair(fullname)
        if '.' in canonical:
            _ensure_parent(canonical)
            # Parent serialization is enforced once at
            # _Execution.__enter__ (see _await_parent_load).  Do NOT
            # gate here: a finder-time wait/restore of the requested
            # lock steals the released count from the gate owner's
            # outer frame in same-spelling races (RuntimeError:
            # cannot release un-acquired lock).  The __enter__ gate
            # releases only the requested spelling while waiting,
            # which is count-balanced.
        if '.' not in canonical:
            origin = _native_origin(canonical)
            if origin is None:
                return None
            return _dual_spec(fullname, canonical)
        # Child of a persistence root.  Native-tree files go through the
        # dual loader (one object, one execution, both spellings).
        # Anything else found through a parent package ``__path__`` (a
        # directory a caller deliberately injected) is delegated via the
        # pass-through loader.
        origin = _native_origin(canonical)
        if origin is not None:
            return _dual_spec(fullname, canonical)
        return None  # no native file: legacy shim / PathFinder handles it


def execute(module):
    """Execute a legacy shim module in its canonical namespace.

    The legacy shims are reached only when the finder has not claimed the
    import first (a fresh interpreter importing by the legacy spelling).
    Their module object is already registered by importlib under the
    canonical name, with ``_initializing`` set on its spec.  Mutating that
    spec in place (never swapping it) and registering the paired spelling
    before execution gives the same single-object/single-execution
    guarantee.  If the dual loader already executed this object, this is a
    no-op; if the paired spelling already completed, this adopts it.
    """
    if module.__dict__.get('_nyvora_cron_loaded'):
        return
    canonical, alias = _pair(module.__name__)
    # Parent serialization head (same gate as the finder path): the
    # single owner loads `cron` via import_module; every other thread
    # waits (locks released) then re-checks _COMPLETED below.  SHIM
    # EAGER SKIP: when this shim executes as an eager child of a
    # natural parent load ON THIS THREAD (the `cron` module lock is
    # ours and its spec is _initializing), waiting would park the
    # loader thread on an event only it can set (proven stall:
    # worker_bootstrap shim -> _await_parent_load -> Event.wait while
    # the natural cron/__init__ waits for this very child).  Skip the
    # wait; the finder-path gate and _Execution 'self' converge this
    # thread's eager cycle.  Cross-thread shims still gate normally.
    _shim_eager = False
    try:
        from importlib import _bootstrap as _cp1
        _cl = _cp1._get_module_lock('cron')
        if getattr(_cl, 'owner', None) == threading.get_ident():
            _ps = getattr(sys.modules.get('cron'), '__spec__', None)
            if _ps is not None and getattr(_ps, '_initializing', False):
                _shim_eager = True
    except Exception:
        pass
    if not _shim_eager and not _in_child_frame(threading.get_ident()):
        # CROSS-THREAD NATURAL-PARENT WAIT: parent `cron` is
        # natural-loading on ANOTHER thread (_initializing, lock not
        # ours).  This shim thread holds its child _ModuleLockManager
        # lock(s); the natural loader's eager `from cron.<child>`
        # blocks acquiring them while this thread blocks on the
        # parent -> proven _DeadlockError cycle (holder in
        # _find_and_load_unlocked parent-import, loader in
        # cron/__init__).  Temp-release ALL cron.* locks this thread
        # holds, poll (bounded) for parent completion (tick bound +
        # _initializing cleared), relay, restore.  The natural
        # loader then executes this child itself (shim re-entry,
        # eager skip); this thread adopts via _COMPLETED below.
        _nat_wait = False
        try:
            _par = sys.modules.get('cron')
            _ps = getattr(_par, '__spec__', None) if _par is not None else None
            if _par is not None and _ps is not None and getattr(_ps, '_initializing', False):
                from importlib import _bootstrap as _cpw
                _po = getattr(_cpw._get_module_lock('cron'), 'owner', None)
                if _po is not None and _po != threading.get_ident():
                    _nat_wait = True
        except Exception:
            pass
        if _nat_wait:
            _wrel = []
            try:
                from importlib import _bootstrap as _cpw2
                _wid = threading.get_ident()
                for _nm in list(sys.modules.keys()):
                    if _nm == 'cron' or _nm.startswith('cron.') or _nm.startswith('nyvora.cron'):
                        try:
                            _lk = _cpw2._get_module_lock(_nm)
                            if getattr(_lk, 'owner', None) == _wid and _lk not in _wrel:
                                _note_lock_release(_lk)
                                _lk.release()
                                _wrel.append(_lk)
                        except Exception:
                            pass
            except Exception:
                pass
            try:
                import time as _tw
                _dl = _tw.monotonic() + 30.0
                while _tw.monotonic() < _dl:
                    _par = sys.modules.get('cron')
                    _ps = getattr(_par, '__spec__', None) if _par is not None else None
                    if _par is not None and _parent_body_done(_par) and not getattr(_ps, '_initializing', True):
                        break
                    threading.Event().wait(0.002)
            finally:
                for _lk in _wrel:
                    _restore_lock(_lk)
            try:
                with _PARENT_LOCK:
                    if _parent_ready_locked():
                        _mark_parent_ready_locked()
                _PARENT_EVENT.set()
            except Exception:
                pass
        else:
            _await_parent_load(module.__name__, module)
    _warn_legacy(canonical)
    _register_child_frame()
    try:
        return _execute_shim_body(module, canonical, alias)
    finally:
        _unregister_child_frame()


def _src_loader_exec(loader, module):
    """Execute *module* via *loader*'s native loader (no nested gate).

    Used by the shim path, which already holds _Execution (exec-lock
    + claim).  Mirrors _DualNameLoader.exec_module's body execution
    without re-opening _Execution.  Spec mutation mirrors the dual
    loader so dataclasses resolving sys.modules[__name__] converge.
    """
    native = loader.native_spec
    spec = module.__spec__
    spec.origin = native.origin
    spec.loader = loader
    spec.cached = native.cached
    spec.submodule_search_locations = native.submodule_search_locations
    spec.has_location = native.has_location
    module.__file__ = native.origin
    module.__cached__ = native.cached
    module.__loader__ = loader
    module.__package__ = spec.parent
    if native.submodule_search_locations is not None:
        module.__path__ = list(native.submodule_search_locations)
    if sys.modules.get(loader.alias) is not module:
        sys.modules.pop(loader.alias, None)
    sys.modules[loader.canonical] = module
    module.__dict__['_nyvora_cron_executing'] = True
    module.__dict__['_nyvora_cron_owner'] = threading.get_ident()
    _set_owner_module(loader.canonical, module)
    previous_name = module.__name__
    module.__name__ = loader.canonical
    try:
        loader.native_loader.exec_module(module)
    finally:
        module.__name__ = previous_name


def _execute_shim_body(module, canonical, alias):
    # Route through _Execution so the shim path shares ONE
    # serialization domain with the finder path: exec-lock queue
    # (both spellings released) -> parent gate -> claim/adopt.
    # The former direct _DualNameLoader.exec_module bypassed the
    # exec-lock, letting a shim claimant hold child locks while the
    # eager parent thread blocked on them (proven legacy N=2
    # deterministic _DeadlockError after the _is_owned fix).
    # _Execution handles completed/self/wait/owner uniformly; the
    # dict-copy adopt below is retained for the F2 shim return
    # contract (caller reads sys.modules[__name__]).
    with _Execution(module, canonical, alias, module.__name__) as _ex:
        if not _ex.should_execute:
            with _OWNERS_LOCK:
                completed = _COMPLETED.get(canonical)
            if completed is not None and completed is not module:
                _publish_both(canonical, alias, completed)
                sys.modules[module.__name__] = completed
                _saved = {k: module.__dict__[k] for k in ('_sys', '_Path', '_src', '_execute', '_nyvora') if k in module.__dict__}
                module.__dict__.clear()
                module.__dict__.update(completed.__dict__)
                module.__dict__.update(_saved)
                module.__dict__['_nyvora_cron_adopted'] = True
            return
        native = _native_spec(canonical)
        if native is None:
            return
        loader = _DualNameLoader(canonical, native)
        # _Execution owns the module now; execute the native source
        # directly (skip the nested _Execution the loader would open).
        _src_loader_exec(loader, module)
    return


if _CronFinder not in sys.meta_path:
    sys.meta_path.insert(0, _CronFinder)
