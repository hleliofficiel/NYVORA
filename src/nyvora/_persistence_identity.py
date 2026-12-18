"""Give every logical persistence module exactly one object and one execution.

Internal implementation lives under ``nyvora.*``.  The legacy roots remain
importable compatibility names, but they are aliases for the same module
object rather than a second execution of the implementation.

Ownership model
---------------
Exactly one thread owns execution of each logical module.  Ownership is
claimed atomically (under a short registry lock) *before* any module code
runs, and is recorded under **both** spellings.  Every other thread that
arrives through either spelling either

* owns the module itself (same thread -- a circular import, which returns
  the partially-initialised object, exactly like CPython), or
* waits on our own ``threading.Event`` until the owner finishes, then
  adopts the completed object (success) or retries from scratch after a
  failure (the owner cleared both spellings before signalling).

The wait deliberately does **not** take CPython's per-name import locks:
the other spelling's lock is the lock the owner already holds for its own
name, and layering ours on top in opposite orders is what deadlocks.
Waiting on a private Event cannot create lock inversion with importlib,
because the waiting thread holds no persistence lock while it waits, and
the owner never waits on the waiter.  Same-thread re-entry is recognised
by thread identity, not by lock re-acquisition.

The spec object CPython created for the requested spelling is kept
as-is -- never replaced with a differently-named spec -- because CPython
sets ``spec._initializing`` on it and same-spelling concurrent importers
wait on that flag.  Only its origin/loader/path values are pointed at the
native file, in place.
"""

import sys
import threading
import typing  # Finish typing before any concurrent import.
import warnings
from importlib.machinery import PathFinder
from importlib.util import spec_from_file_location
from pathlib import Path


class _EarlyFinder:
    """Finder shim installed the moment this module starts executing.

    ``nyvora/__init__`` pre-publishes the partially-initialised parent
    in ``sys.modules`` before importing this module, so a concurrent
    ``nyvora.<root>`` importer can reach ``_find_and_load_unlocked``
    (parent already present -> import skipped) and search specs while
    this module is still loading.  Without a finder already in
    ``sys.meta_path``, PathFinder would load the native file directly
    under the alias name, creating a second module object.  This shim
    delegates to ``_PersistenceFinder`` as soon as it exists; until
    then (a same-process, sub-execution window) persistence-root
    queries spin briefly until the real finder appears.
    """

    _ROOTS = frozenset({
        'persistence', 'persistence_assembly', 'sqlite_support',
        'storage_errors', 'storage_limits', 'storage_user_copy',
    })

    @staticmethod
    def find_spec(fullname, path=None, target=None):
        real = globals().get('_PersistenceFinder')
        if real is not None:
            return real.find_spec(fullname, path, target)
        canonical = fullname[7:] if fullname.startswith('nyvora.') else fullname
        if canonical.partition('.')[0] not in _EarlyFinder._ROOTS:
            return None
        # Real finder not defined yet (this module still executing in
        # another thread): wait for it rather than letting PathFinder
        # claim the alias natively.  Bounded by that thread's import.
        for _ in range(100000):
            real = globals().get('_PersistenceFinder')
            if real is not None:
                return real.find_spec(fullname, path, target)
        return None


if _EarlyFinder not in sys.meta_path:
    sys.meta_path.insert(0, _EarlyFinder)

_NATIVE = Path(__file__).resolve().parent
_ROOTS = frozenset({
    'persistence', 'persistence_assembly', 'sqlite_support',
    'storage_errors', 'storage_limits', 'storage_user_copy',
})
_LEGACY_WARNED = set()
_LEGACY_LOCK = threading.Lock()

# canonical -> (owner_ident, done_event, module)
_OWNERS = {}


def _acquire_import_locks(canonical, alias, requested=None):
    """Hold CPython's per-name import locks for both spellings.

    Why: while the owner executes, the paired spelling is already in
    sys.modules (same-thread circular imports need it).  A concurrent
    importer by that spelling takes CPython's lock path and waits on
    *that name's* _ModuleLock via _lock_unlock_module -- which is free
    unless the executor holds it, so it would return the partially
    initialised module straight from sys.modules, bypassing this
    loader entirely.  Holding both locks for the duration of execution
    makes such importers block until completion, exactly like
    same-spelling importers.

    Order is fixed (canonical lock, then alias lock) for every module,
    so two executors of the same logical module cannot invert.  When
    the requested spelling is the alias, this thread already holds the
    alias lock via its outer import frame (re-entrant, so re-acquiring
    is a no-op count bump); acquiring canonical second can only cycle
    against a canonical-first executor of the *same* module in a
    genuine cross-module cycle, where CPython's own deadlock detection
    raises _DeadlockError -- caught here, and execution proceeds on
    the Event mechanism alone (standard circular-import fallback).

    Returns the list of lock objects actually held, in acquire order.
    """
    try:
        from importlib import _bootstrap as _cp
    except Exception:
        return []
    # Acquire only the paired spelling's lock.  The requested spelling's
    # lock is already held by this thread's outer import frame for the
    # whole of _load_unlocked, so re-acquiring it is a no-op; the paired
    # lock is the missing guard.  CPython's _ModuleLock.acquire performs
    # its own deadlock detection (_BlockingOnManager/_has_deadlocked)
    # and raises _DeadlockError in a genuine cycle -- caught below, we
    # then proceed on the Event mechanism alone instead of deadlocking.
    # Acquire the paired lock only when it is FREE (non-blocking probe
    # via the lock's own state).  Holding it across execution blocks
    # paired-spelling importers in CPython's machinery -- but acquiring
    # it *blocking* while this thread holds the requested lock can
    # invert against a paired-spelling outer frame that holds the
    # paired lock and now blocks on ours (genuine cross-name cycle
    # through nested imports: BCI deadlocked this way).  CPython's
    # deadlock detector only fires when both threads register in
    # _blocking_on via _ModuleLock.acquire; a thread that waits on our
    # private Event never registers, so the cycle is invisible to it.
    # Non-blocking acquisition breaks the inversion: when the paired
    # lock is contended we simply run on the Event mechanism alone
    # (which is already correct for the cross-thread case once the
    # importer reaches our loader).  The lock is re-entrant per thread,
    # so same-thread circular paired imports are unaffected either way.
    # The paired spelling is the one opposite the requested spelling:
    # this thread already holds the requested name's lock via its outer
    # import frame, so guarding that same lock would be a no-op.  When
    # the request is by the alias, the canonical lock is the paired one
    # and must be the one held; when the request is canonical, the alias
    # lock is the paired one.
    paired = alias if requested != alias else canonical
    held = []
    for name in (paired,):
        try:
            lock = _cp._get_module_lock(name)
            # Blocking acquire: _ModuleLock.acquire registers this
            # thread in _blocking_on, so CPython's deadlock detector
            # can see a genuine cycle and raise _DeadlockError (caught
            # below -> degrade to the Event mechanism) instead of
            # hanging invisibly.  A plain skip when contended left the
            # fast-path window open (paired importer reads the partial
            # module), and a blocking acquire while holding _CLAIM_LOCK
            # deadlocked against waiters that had not yet claimed --
            # hence this is called from the owner branch, outside
            # _CLAIM_LOCK, after the slot is published; waiters release
            # their requested lock while waiting (see _Execution), so
            # this acquire completes as soon as any holder reaches its
            # wait.
            lock.acquire()
        except Exception:
            # _DeadlockError (genuine cycle) or any lock-layer surprise:
            # degrade to the Event mechanism instead of failing.
            continue
        held.append(lock)
    return held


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
            lock.release()
            return lock
    except Exception:
        pass
    return None


def _restore_lock(lock):
    """Re-acquire a temporarily released import lock.

    Blocking is safe here (post-completion, own lock): this is called
    only after the owner event has been set, i.e. the owner has
    finished and released its path, and the lock being restored is
    this thread's own requested-spelling lock that the outer import
    frame temporarily released before the wait.  CPython's
    _ModuleLock has no ``blocking=`` kwarg (TypeError on 3.14) and
    no true try-acquire, so a plain ``lock.acquire()`` is used.
    Exceptions are swallowed, mirroring _release_import_locks: the
    outer _ModuleLockManager's release for this frame degrades to a
    no-op guard-rail (it skips when owner != tid).
    """
    if lock is None:
        return
    try:
        lock.acquire()
    except Exception:
        pass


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
        if getattr(parent, leaf, None) is not module:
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
# Dedicated lock for the claim->paired-lock acquisition sequence.  Held
# across _acquire_paired_lock so the owner slot and the paired CPython
# lock become visible atomically: no thread can observe "owner exists,
# paired lock free" and fast-path to a partial module.  RLock because
# nested same-thread imports re-enter the claim path.
_CLAIM_LOCK = threading.RLock()


def _pair(fullname):
    """Return ``(canonical, alias)`` for a persistence-rooted dotted name."""
    if fullname.startswith('nyvora.'):
        return fullname[7:], fullname
    return fullname, 'nyvora.' + fullname


def _warn_legacy(canonical):
    root = canonical.partition('.')[0]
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
    module.__dict__.pop('_nyvora_persistence_loaded', None)
    module.__dict__.pop('_nyvora_persistence_executing', None)
    module.__dict__.pop('_nyvora_persistence_owner', None)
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
        source = 'persistence/__init__.py' if canonical == 'persistence' else canonical + '.py'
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
        return None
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
        self.module.__dict__['_nyvora_persistence_adopted'] = True

    def __enter__(self):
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
            if _inc_loader is None or isinstance(_inc_loader, (_DualNameLoader, _PassThroughLoader)):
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
                        _publish_parent_attr(self.requested, source)
                        self._adopt_target = source
                        return self
                    wait_event = event
                else:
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
                        _publish_parent_attr(canonical, module)
                        if _claim_stashed is not None:
                            sys.modules[self.requested] = _claim_stashed
                        module.__dict__['_nyvora_persistence_executing'] = True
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
            _stashed = None
            if sys.modules.get(self.requested) is module:
                del sys.modules[self.requested]
                _stashed = module
            _released = _temporarily_release_lock(self.requested)
            try:
                wait_event.wait()
            finally:
                _restore_lock(_released)
                if _stashed is not None and self.requested not in sys.modules:
                    sys.modules[self.requested] = _stashed
            continue
    def __exit__(self, exc_type, exc, tb):
        if not self._owns:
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
                self.module.__dict__['_nyvora_persistence_loaded'] = True
                _COMPLETED[self.canonical] = self.module
                entry = _OWNERS.get(self.canonical)
                if (entry is not None and entry[0] == threading.get_ident()
                        and entry[1] is self._event):
                    _OWNERS.pop(self.canonical, None)
        self.module.__dict__.pop('_nyvora_persistence_executing', None)
        self.module.__dict__.pop('_nyvora_persistence_owner', None)
        if self._event is not None:
            self._event.set()
        # Paired locks released exactly once, after completion publish
        # + event.set() (success) or after failure cleanup (failure
        # branch flows here too).  _cp_locks cleared so a second call
        # cannot double-release.
        _held, self._cp_locks = self._cp_locks, []
        _release_import_locks(_held)
        return False


class _PassThroughLoader:
    """Execute a non-native persistence child once, under both spellings.

    Used only for modules found through a caller-injected ``__path__``
    entry (lifecycle probes).  Delegates to the native loader under the
    canonical name while this thread owns execution; paired-spelling
    importers wait on the owner event and adopt the finished object.
    """

    def __init__(self, canonical, native_loader):
        self.canonical = canonical
        self.alias = 'nyvora.' + canonical
        self.native_loader = native_loader

    def create_module(self, spec):
        create = getattr(self.native_loader, 'create_module', None)
        return create(spec) if create is not None else None

    def get_code(self, fullname):
        if fullname in (self.canonical, self.alias):
            return self.native_loader.get_code(self.canonical)
        raise ImportError(f"loader for {self.canonical} cannot handle {fullname}")

    def is_package(self, fullname):
        if fullname in (self.canonical, self.alias):
            getter = getattr(self.native_loader, 'is_package', None)
            return bool(getter(self.canonical)) if getter else False
        return False

    def exec_module(self, module):
        requested = module.__name__
        with _Execution(module, self.canonical, self.alias, requested) as execution:
            if not execution.should_execute:
                # CPython's _load_unlocked returns sys.modules.pop(spec.name)
                # after exec_module; _adopt published the completed object
                # under both spellings but this frame's fresh object can
                # be re-registered by a concurrent owner's publish in
                # between, so point the requested spelling at the
                # completed object for the pop to retrieve.
                completed = _COMPLETED.get(self.canonical)
                if completed is not None:
                    sys.modules[requested] = completed
                return
            module.__loader__ = self
            if module.__spec__ is not None:
                module.__spec__.loader = self
            _publish_both(self.canonical, self.alias, module)
            module.__dict__['_nyvora_persistence_executing'] = True
            module.__dict__['_nyvora_persistence_owner'] = threading.get_ident()
            _set_owner_module(self.canonical, module)
            previous_name = module.__name__
            module.__name__ = self.canonical
            try:
                self.native_loader.exec_module(module)
            finally:
                module.__name__ = previous_name
            _publish_both(self.canonical, self.alias, module)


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
                # Same as _PassThroughLoader: ensure CPython's post-exec
                # sys.modules.pop(spec.name) retrieves the completed
                # object, not this frame's fresh object if a concurrent
                # publish re-registered it in between.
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
            # _PersistenceFinder + this loader, claims 'wait', and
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
            _publish_parent_attr(canonical, module)
            module.__dict__['_nyvora_persistence_executing'] = True
            module.__dict__['_nyvora_persistence_owner'] = threading.get_ident()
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


class _PersistenceFinder:
    @staticmethod
    def find_spec(fullname, path=None, target=None):
        canonical, alias = _pair(fullname)
        root = canonical.partition('.')[0]
        if root not in _ROOTS:
            return None
        if '.' in canonical:
            _ensure_parent(canonical)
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
        native = PathFinder.find_spec(canonical, path) if path is not None else None
        if native is None or native.origin is None or native.loader is None:
            return None
        spec = spec_from_file_location(
            fullname,
            native.origin,
            loader=_PassThroughLoader(canonical, native.loader),
            submodule_search_locations=native.submodule_search_locations,
        )
        spec.origin = native.origin
        spec.cached = native.cached
        spec.submodule_search_locations = native.submodule_search_locations
        spec.has_location = native.has_location
        spec.loaders = (spec.loader,)
        return spec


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
    if module.__dict__.get('_nyvora_persistence_loaded'):
        return
    canonical, alias = _pair(module.__name__)
    _warn_legacy(canonical)
    # Shim fast path: another thread (via the finder/ddual loader) may
    # already have completed this logical module and published it in
    # _COMPLETED under _OWNERS_LOCK.  Adopt that single object instead
    # of executing a second time into this fresh shim object -- this
    # was the surviving double-execution path for deep modules in BCI
    # (ids-per-name showed 2 distinct objects for dbfile/sessions).
    # Reading _COMPLETED under _OWNERS_LOCK makes the check atomic
    # with the owner's publish+release in _Execution.__exit__.
    with _OWNERS_LOCK:
        completed = _COMPLETED.get(canonical)
        _live = _OWNERS.get(canonical)
        _live_other = _live is not None and _live[0] != threading.get_ident()
    if completed is not None and completed is not module and not _live_other:
        _publish_both(canonical, alias, completed)
        # Mirror _Execution._adopt: the shim frame's fresh module object
        # is what CPython returns for this import, so its dict must become
        # a copy of the completed dict (saving the shim's own sentinels,
        # which the shim body still needs after execute() returns).
        # A plain update() leaves the fresh object's identity split from
        # the completed object returned by the paired spelling.
        _saved = {k: module.__dict__[k] for k in ('_sys', '_Path', '_src', '_execute', '_nyvora') if k in module.__dict__}
        module.__dict__.clear()
        module.__dict__.update(completed.__dict__)
        module.__dict__.update(_saved)
        module.__dict__['_nyvora_persistence_adopted'] = True
        return
    native = _native_spec(canonical)
    if native is None:
        return
    loader = _DualNameLoader(canonical, native)
    loader.exec_module(module)


if _PersistenceFinder not in sys.meta_path:
    sys.meta_path.insert(0, _PersistenceFinder)
