"""Cron job scheduling for NYVORA Agent: scheduled tasks (cron expressions, intervals, one-shot),
self-scheduled reminders, isolated sessions. The gateway daemon (``nyvora gateway [install]``) ticks
the scheduler every 60 seconds; a file lock prevents duplicate execution across processes.
"""

# Install Cron import admission before the first child lock can block this
# natural parent. A competing worker_bootstrap import can already hold that
# child lock while waiting for us; the identity hook handles that exact waiter.
import nyvora as _nyvora

# The restart-safe external worker runs as ``-m cron.scheduler``, which executes this package
# first: boot PM dependencies before ``cron.jobs`` reaches a third-party import. A no-op
# unless ``_launch_external_cron_worker`` marked this process. See cron/worker_bootstrap.py.
from cron.worker_bootstrap import worker_bootstrap as _boot_external_worker

_boot_external_worker()

# Lazy public surface (PEP 562). The eager ``from cron.jobs import (...)`` /
# ``from cron.scheduler import tick`` form made *importing this package*
# execute both children on the importing thread. Concurrent cold
# first-imports of different cron children then raced the eagerly-loading
# parent: a child claimant held its own module lock while the parent
# thread blocked acquiring it (circular-import lock inversion ->
# cross-thread _DeadlockError / parked stalls, reproduced on the
# pre-lazy tree). Deferring those symbol imports to first attribute
# access removes the cycle at its source; the canonical submodules
# (cron.jobs / cron.scheduler, loaded once each via the identity finder)
# remain the single owners of the returned objects.
#
# Evidence for caching: no test patches ``cron.tick`` / ``cron.create_job``
# (patch targets are ``cron.scheduler.tick`` / module attributes of the
# submodules, which PEP 562 does not intercept). Caching the resolved
# attribute in this package's dict mirrors the former eager binding and
# keeps ``parent.tick is scheduler.tick`` stable thereafter; a later
# explicit ``setattr(cron, 'tick', x)`` still wins because __getattr__
# only runs on a dict miss. Resolution always goes through the canonical
# ``cron.*`` submodule in sys.modules so both spellings return the
# identical object.
#
# Everything a run does after its body (status + next run, execution ledger, incidents, failure
# copy, response/media repair, the worker's delivery queue) runs minutes after the job started. A
# process spanning an in-place `nyvora update` would resolve a first-time import there against the
# NEW file on disk while its cached siblings are OLD (`cannot import name ...`), after the output
# was written and before it was recorded or delivered. Load that tail with the package so it stays
# on the generation this process booted on (tests/cron/test_completion_tail_imports.py).
# The tail modules import scheduler/jobs only lazily (inside functions),
# so keeping them eager does not re-introduce the parent cycle: importing
# jobs/scheduler concurrently with the tail no longer requires this
# parent's thread to take their locks mid-body.
#
# EAGER TAIL RESTORED (generation contract): tests/cron/
# test_completion_tail_imports.py proves `import cron` must load the
# whole tail on this process's boot generation, so a run spanning an
# in-place update records against OLD cached siblings.  The tail is
# eager again; concurrency safety is provided by _cron_identity's
# serialized execution lock + owner-exact restore credits, which
# queue concurrent child claimants WITHOUT CPython locks held
# instead of racing the eager parent thread for them.
from cron import (
    delivery_outcome, delivery_queue, incidents, lifecycle_guard, notepad, occurrences, quota_hold,
    scheduler_authority, scheduler_failure_copy, scheduler_worker_failure, unreachable_retry,
)
from gateway import media_policy, media_repair, response_filters
from gateway.outbound import send  # explicit `deliver: <platform>:<chat>` targets resolve and send here
from nyvora.cli import sqlite_util

__all__ = [
    "JOBS_FILE",
    "create_job",
    "get_job",
    "list_jobs",
    "pause_job",
    "rearm_oneshot",
    "remove_job",
    "resume_job",
    "tick",
    "trigger_job",
    "update_job",
]

# name -> (canonical submodule, attribute on it). JOBS_FILE lives in
# cron.jobs alongside the job functions.
_LAZY_SYMBOLS = {
    "JOBS_FILE": ("cron.jobs", "JOBS_FILE"),
    "create_job": ("cron.jobs", "create_job"),
    "get_job": ("cron.jobs", "get_job"),
    "list_jobs": ("cron.jobs", "list_jobs"),
    "pause_job": ("cron.jobs", "pause_job"),
    "rearm_oneshot": ("cron.jobs", "rearm_oneshot"),
    "remove_job": ("cron.jobs", "remove_job"),
    "resume_job": ("cron.jobs", "resume_job"),
    "trigger_job": ("cron.jobs", "trigger_job"),
    "update_job": ("cron.jobs", "update_job"),
    "tick": ("cron.scheduler", "tick"),
}

# Set only after this module body has fully executed. The identity
# layer (_cron_identity._parent_body_done) reads the package *dict*
# directly and never triggers __getattr__, so readiness checks stay
# free of lazy loads / lock re-entry.
__cron_parent_body_done__ = True


def __getattr__(name):
    import importlib
    import sys

    target = _LAZY_SYMBOLS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    submodule_name, attr = target
    module = sys.modules.get(submodule_name)
    if module is None:
        module = importlib.import_module(submodule_name)
    value = getattr(module, attr)
    # Cache like the former eager binding (see note above); an explicit
    # later setattr on this package still wins (dict hit beats getattr).
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
