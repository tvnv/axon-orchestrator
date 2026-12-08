"""Evidence Store API v1 — stable checkpoint transport (tvnv/axon-orchestrator#45).

The API publishes and serves the *checkpoints* of a mission: the confirmed
state, the role and session to resume, the exact SHA, the next action, the
remaining budget and the references of the proofs that support it.

It is a dedicated NUC service with a stable address, independent from Axon
and from the Gateway, and it reuses the canonical evidence layer of
``tvnv/axon-execution-mcp#770`` instead of duplicating it.
"""

from __future__ import annotations

from .canonical import (
    CANONICAL_DIGESTS,
    CANONICAL_REPOSITORY,
    CANONICAL_REVISION,
    CanonicalUnavailable,
    load_canonical,
    resolve_canonical_root,
)
from .client import Checkpoint, EvidenceStoreClient, EvidenceStoreError
from .contract import (
    API_MAJOR,
    API_VERSION,
    CHECKPOINT_ROLES,
    CHECKPOINT_STATES,
    ERR_FORBIDDEN,
    ERR_IDEMPOTENCY_CONFLICT,
    ERR_INTERNAL,
    ERR_INVALID_REQUEST,
    ERR_NOT_FOUND,
    ERR_REVISION_CONFLICT,
    ERR_UNAUTHORIZED,
    ERR_UNAVAILABLE,
    ERROR_CODES,
    ERROR_STATUS,
    ContractError,
    PublishRequest,
    contract_descriptor,
    negotiate_version,
)
from .store import (
    CheckpointError,
    CheckpointNotFound,
    CheckpointStore,
    IdempotencyConflict,
    PublishResult,
    RevisionConflict,
    checkpoint_key,
)

__all__ = [
    "API_MAJOR",
    "API_VERSION",
    "CANONICAL_DIGESTS",
    "CANONICAL_REPOSITORY",
    "CANONICAL_REVISION",
    "CHECKPOINT_ROLES",
    "CHECKPOINT_STATES",
    "Checkpoint",
    "CheckpointError",
    "CheckpointNotFound",
    "CheckpointStore",
    "ContractError",
    "ERROR_CODES",
    "ERROR_STATUS",
    "ERR_FORBIDDEN",
    "ERR_IDEMPOTENCY_CONFLICT",
    "ERR_INTERNAL",
    "ERR_INVALID_REQUEST",
    "ERR_NOT_FOUND",
    "ERR_REVISION_CONFLICT",
    "ERR_UNAUTHORIZED",
    "ERR_UNAVAILABLE",
    "EvidenceStoreClient",
    "EvidenceStoreError",
    "IdempotencyConflict",
    "PublishRequest",
    "PublishResult",
    "RevisionConflict",
    "CanonicalUnavailable",
    "checkpoint_key",
    "contract_descriptor",
    "load_canonical",
    "negotiate_version",
    "resolve_canonical_root",
]
