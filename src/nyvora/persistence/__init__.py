"""Backend-neutral persistence contracts for NYVORA.

This package defines what the application is allowed to ask persistence to do: identity primitives, the profile scope, an error taxonomy, capability declarations, and (in sibling capability modules) the 22 repository protocols a store handle carries as named attributes, among 34 ``Protocol`` classes, with their typed domain records. It never imports a database driver, SQL type, or backend package; backends implement these contracts elsewhere.

Core surface: identifiers, paging, JSON value shape, scope, errors, capabilities, timestamp and visibility conventions. Contract folders import ``persistence.core``; ``conversation`` also imports ``authority``, ``gateway`` imports ``conversation``, and ``workers`` imports ``authority`` and ``conversation``.

There is no public unit-of-work at this boundary: atomic transitions are domain operations on the owning repository.
"""

from __future__ import annotations

# A child importer may already own the lock for core or a contract.
# Resolve re-exports on demand, never while holding the package init lock.
from importlib import import_module as _import_module

_EXPORTS = {
    "SessionArtifacts": ".core.artifacts",
    "PersistenceCapabilities": ".core.capabilities",
    "ProfileScope": ".core.context",
    "RowVisibility": ".core.conventions",
    "ensure_utc": ".core.conventions",
    "AwaitableRepository": ".core.aio",
    "AwaitableStore": ".core.aio",
    "AuthorityRefusal": ".core.errors",
    "CapabilityUnsupported": ".core.errors",
    "CompressionBusy": ".core.errors",
    "CompressionClosed": ".core.errors",
    "CompressionInProgress": ".core.errors",
    "CompressionPublishRefused": ".core.errors",
    "Conflict": ".core.errors",
    "CooldownRestoreRefused": ".core.errors",
    "CorruptStoreError": ".core.errors",
    "DeclarativeDrift": ".core.errors",
    "DeletedWalGeneration": ".core.errors",
    "DiskFull": ".core.errors",
    "ExportTooLarge": ".core.errors",
    "FenceStale": ".core.errors",
    "HeldRowRewritten": ".core.errors",
    "MUTATION_GUARD_REFUSALS": ".core.errors",
    "MalformedSchema": ".core.errors",
    "NotFound": ".core.errors",
    "PERSISTENCE_ERROR_CAUSES": ".core.errors",
    "PermanentStoreError": ".core.errors",
    "PersistenceError": ".core.errors",
    "ProofRejected": ".core.errors",
    "PruneRowStale": ".core.errors",
    "PruneRowUnresolved": ".core.errors",
    "RetiredSessionError": ".core.errors",
    "RewindRefusalReason": ".core.errors",
    "RewindRefused": ".core.errors",
    "STORE_FAILURES": ".core.errors",
    "SearchIndexCorrupt": ".core.errors",
    "SessionLedgered": ".core.errors",
    "SessionRowMissing": ".core.errors",
    "SessionWriteGuarded": ".core.errors",
    "StaleFenceKind": ".core.errors",
    "StoreContention": ".core.errors",
    "StoreQuarantined": ".core.errors",
    "StoreReplaced": ".core.errors",
    "StoreUnavailable": ".core.errors",
    "TransientStoreError": ".core.errors",
    "TurnLeaseLost": ".core.errors",
    "UnknownExecution": ".core.errors",
    "busy_refusal": ".core.errors",
    "AuthorityEpoch": ".core.fences",
    "ExecutionGeneration": ".core.fences",
    "SessionRevision": ".core.fences",
    "StorageHealth": ".core.health",
    "StorageProbe": ".core.health",
    "StorageState": ".core.health",
    "ClaimToken": ".core.identity",
    "ContinuationToken": ".core.identity",
    "DelegationId": ".core.identity",
    "JsonValue": ".core.identity",
    "MessageId": ".core.identity",
    "Page": ".core.identity",
    "PageRequest": ".core.identity",
    "SessionId": ".core.identity",
    "TopicAlreadyLinked": ".gateway.routing",
    "ProfileIdentityCollision": ".housekeeping.profile_identity",
}


def __getattr__(name):
    source = _EXPORTS.get(name)
    if source is None:
        raise AttributeError(name)
    value = getattr(_import_module(source, __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | _EXPORTS.keys())


__all__ = [
    "MUTATION_GUARD_REFUSALS",
    "PERSISTENCE_ERROR_CAUSES",
    "STORE_FAILURES",
    "AuthorityEpoch",
    "AuthorityRefusal",
    "AwaitableRepository",
    "AwaitableStore",
    "CapabilityUnsupported",
    "ClaimToken",
    "CompressionBusy",
    "CompressionClosed",
    "CompressionInProgress",
    "CompressionPublishRefused",
    "Conflict",
    "ContinuationToken",
    "CooldownRestoreRefused",
    "CorruptStoreError",
    "DeclarativeDrift",
    "DelegationId",
    "DeletedWalGeneration",
    "DiskFull",
    "ExecutionGeneration",
    "ExportTooLarge",
    "FenceStale",
    "HeldRowRewritten",
    "JsonValue",
    "MalformedSchema",
    "MessageId",
    "NotFound",
    "Page",
    "PageRequest",
    "PermanentStoreError",
    "PersistenceCapabilities",
    "PersistenceError",
    "ProfileIdentityCollision",
    "ProfileScope",
    "ProofRejected",
    "PruneRowStale",
    "PruneRowUnresolved",
    "RetiredSessionError",
    "RewindRefusalReason",
    "RewindRefused",
    "RowVisibility",
    "SearchIndexCorrupt",
    "SessionArtifacts",
    "SessionId",
    "SessionLedgered",
    "SessionRevision",
    "SessionRowMissing",
    "SessionWriteGuarded",
    "StaleFenceKind",
    "StorageHealth",
    "StorageProbe",
    "StorageState",
    "StoreContention",
    "StoreQuarantined",
    "StoreReplaced",
    "StoreUnavailable",
    "TopicAlreadyLinked",
    "TransientStoreError",
    "TurnLeaseLost",
    "UnknownExecution",
    "busy_refusal",
    "ensure_utc",
]
