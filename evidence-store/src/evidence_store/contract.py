"""Versioned wire contract of the Evidence Store API v1 (issue #45).

This module is the single declaration of the v1 contract: field names, value
vocabularies, error codes and the compatibility rules a v1 client relies on.
The HTTP service, the CLI and the client all read the contract from here, so
an additive evolution cannot silently diverge between a producer and its
consumers.

Contract rules (v1):

* the contract is **versioned** (``API_VERSION``) and served by
  ``GET /v1/contract``; a client announces the version it speaks through the
  ``Accept-Version`` header;
* an **additive** evolution (a new optional field, a new endpoint, a new
  error ``detail``) keeps every v1.0 field, its type and its meaning, so a
  client written against v1.0 keeps working.  Removing or retyping a field is
  a breaking change and requires a new major version;
* a client that receives a *newer minor* version ignores the unknown fields
  (see :mod:`evidence_store.client`) — it never fails on an extra key;
* errors are stable: the ``code`` vocabulary below never changes meaning
  inside a major version.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

#: Major version of the API surface (the ``/v1`` path prefix).
API_MAJOR = 1

#: Full contract version of the current implementation.
API_VERSION = "1.0"

#: Every contract version this build can speak.
SUPPORTED_API_VERSIONS = ("1.0",)

#: Environment header/field used to scope every read and write.
ENVIRONMENTS = ("DEV", "PREPROD", "PROD")

# ---------------------------------------------------------------------------
# Error vocabulary (stable inside a major version)
# ---------------------------------------------------------------------------

#: The request does not satisfy the contract.
ERR_INVALID_REQUEST = "invalid_request"
#: Credentials are missing or wrong.
ERR_UNAUTHORIZED = "unauthorized"
#: The caller is authenticated but not allowed to touch that scope.
ERR_FORBIDDEN = "forbidden"
#: The checkpoint, revision or evidence does not exist.
ERR_NOT_FOUND = "not_found"
#: The expected revision is not the current revision (stale write refused).
ERR_REVISION_CONFLICT = "revision_conflict"
#: The idempotency key was already used with a different request.
ERR_IDEMPOTENCY_CONFLICT = "idempotency_conflict"
#: The store could not be reached or locked.
ERR_UNAVAILABLE = "unavailable"
#: An unexpected server-side failure.
ERR_INTERNAL = "internal"

ERROR_CODES = (
    ERR_INVALID_REQUEST,
    ERR_UNAUTHORIZED,
    ERR_FORBIDDEN,
    ERR_NOT_FOUND,
    ERR_REVISION_CONFLICT,
    ERR_IDEMPOTENCY_CONFLICT,
    ERR_UNAVAILABLE,
    ERR_INTERNAL,
)

#: HTTP status associated with each error code. The mapping is part of the
#: contract: a client may rely on it without parsing the body.
ERROR_STATUS = {
    ERR_INVALID_REQUEST: 400,
    ERR_UNAUTHORIZED: 401,
    ERR_FORBIDDEN: 403,
    ERR_NOT_FOUND: 404,
    ERR_REVISION_CONFLICT: 409,
    ERR_IDEMPOTENCY_CONFLICT: 409,
    ERR_UNAVAILABLE: 503,
    ERR_INTERNAL: 500,
}

# ---------------------------------------------------------------------------
# Checkpoint vocabulary
# ---------------------------------------------------------------------------

#: Confirmed state of a checkpoint. The vocabulary is closed in v1: a new
#: state is a contract change, not an additive one.
CHECKPOINT_STATES = (
    "PENDING",
    "ACTOR_RUNNING",
    "ACTOR_DONE",
    "REVIEWER_READY",
    "REVIEWER_RUNNING",
    "REVIEW_DONE",
    "FIX_REQUIRED",
    "FIX_RUNNING",
    "DONE",
    "BLOCKED",
)

#: Role expected to resume the mission from that checkpoint.
CHECKPOINT_ROLES = ("ACTOR", "REVIEWER", "FIX", "NONE")

#: Fields of the ``checkpoint`` object. A v1.0 client requires exactly
#: these; an additive evolution may only add *optional* fields.
CHECKPOINT_REQUIRED_FIELDS = (
    "checkpoint_id",
    "mission_id",
    "step_id",
    "revision",
    "revision_id",
    "state",
    "role",
    "session_id",
    "sha",
    "next_action",
    "budget_remaining_seconds",
    "evidence_refs",
    "lot",
    "attempt",
    "observed_at",
    "published_at",
    "status",
)

#: Optional fields a v1.0 client tolerates but does not require.
CHECKPOINT_OPTIONAL_FIELDS = ("publisher", "provenance")

_SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@/-]{0,199}$")


class ContractError(ValueError):
    """The request violates the v1 contract.

    The message never carries a secret: the API minimises every payload
    before persistence and redacts the error surface before it is sent.
    """

    def __init__(self, message: str, *, code: str = ERR_INVALID_REQUEST,
                 details: Mapping[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.details = dict(details or {})


def require_text(value: Any, field_name: str, *, max_length: int = 512) -> str:
    """Return a non-empty, size-bounded string or raise :class:`ContractError`."""
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"{field_name} must be a non-empty string")
    text = value.strip()
    if len(text) > max_length:
        raise ContractError(f"{field_name} must not exceed {max_length} characters")
    return text


def require_identifier(value: Any, field_name: str) -> str:
    """Return a durable identifier with a stable, documented shape."""
    text = require_text(value, field_name, max_length=200)
    if not _ID_RE.match(text):
        raise ContractError(f"{field_name} has an unsupported shape")
    return text


def require_sha(value: Any, field_name: str = "sha") -> str:
    """Return a full 40-hexadecimal commit SHA."""
    text = require_text(value, field_name, max_length=40)
    if not _SHA_RE.match(text):
        raise ContractError(f"{field_name} must be a full 40-character commit SHA")
    return text.lower()


def require_state(value: Any) -> str:
    """Return a state of the closed v1 vocabulary."""
    text = require_text(value, "state", max_length=64).upper()
    if text not in CHECKPOINT_STATES:
        raise ContractError(
            "state must be one of " + ", ".join(CHECKPOINT_STATES)
        )
    return text


def require_role(value: Any) -> str:
    """Return a role of the closed v1 vocabulary."""
    text = require_text(value, "role", max_length=64).upper()
    if text not in CHECKPOINT_ROLES:
        raise ContractError(
            "role must be one of " + ", ".join(CHECKPOINT_ROLES)
        )
    return text


def require_revision(value: Any) -> int:
    """Return the expected revision: a non-negative integer."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ContractError("expected_revision must be an integer")
    if value < 0:
        raise ContractError("expected_revision must not be negative")
    return value


def require_evidence_refs(value: Any) -> list[dict[str, Any]]:
    """Return the list of durable evidence references of a checkpoint."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ContractError("evidence_refs must be a list")
    refs: list[dict[str, Any]] = []
    for index, item in enumerate(value):
        if not isinstance(item, Mapping):
            raise ContractError(f"evidence_refs[{index}] must be an object")
        ref_id = require_identifier(item.get("id"), f"evidence_refs[{index}].id")
        ref: dict[str, Any] = {"id": ref_id}
        native_ref = item.get("native_ref")
        if native_ref is not None:
            ref["native_ref"] = require_text(
                native_ref, f"evidence_refs[{index}].native_ref", max_length=1024
            )
        fingerprint = item.get("fingerprint")
        if fingerprint is not None:
            ref["fingerprint"] = require_text(
                fingerprint, f"evidence_refs[{index}].fingerprint", max_length=128
            )
        refs.append(ref)
    return refs


@dataclass(frozen=True)
class PublishRequest:
    """A validated request to publish one immutable checkpoint revision."""

    tenant: str
    environment: str
    mission_id: str
    step_id: str
    expected_revision: int
    idempotency_key: str
    state: str
    role: str
    session_id: str | None
    sha: str | None
    next_action: str | None
    budget_remaining_seconds: float | None
    evidence_refs: list[dict[str, Any]] = field(default_factory=list)
    lot: str | None = None
    attempt: int | None = None
    native_ref: str = ""
    observed_at: str | None = None
    publisher: str | None = None
    provenance: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_mapping(
        cls,
        value: Mapping[str, Any],
        *,
        mission_id: str | None = None,
        step_id: str | None = None,
    ) -> PublishRequest:
        """Validate a raw request body into a :class:`PublishRequest`.

        ``mission_id`` / ``step_id`` come from the path; the body may repeat
        them but must agree with the path when it does.
        """
        if not isinstance(value, Mapping):
            raise ContractError("request body must be a JSON object")
        data = dict(value)

        def _path_or_body(path_value: str | None, name: str) -> str:
            body_value = data.get(name)
            if path_value is not None and body_value is not None:
                if require_identifier(body_value, name) != require_identifier(
                    path_value, name
                ):
                    raise ContractError(f"{name} does not match the request path")
                return require_identifier(path_value, name)
            if path_value is not None:
                return require_identifier(path_value, name)
            return require_identifier(body_value, name)

        def _optional_text(name: str, max_length: int = 512) -> str | None:
            raw = data.get(name)
            if raw is None:
                return None
            return require_text(raw, name, max_length=max_length)

        attempt_raw = data.get("attempt")
        attempt: int | None = None
        if attempt_raw is not None:
            if isinstance(attempt_raw, bool) or not isinstance(attempt_raw, int):
                raise ContractError("attempt must be an integer")
            if attempt_raw < 0:
                raise ContractError("attempt must not be negative")
            attempt = attempt_raw

        budget_raw = data.get("budget_remaining_seconds")
        budget: float | None = None
        if budget_raw is not None:
            if isinstance(budget_raw, bool) or not isinstance(
                budget_raw, (int, float)
            ):
                raise ContractError("budget_remaining_seconds must be a number")
            budget = float(budget_raw)
            if budget < 0:
                raise ContractError("budget_remaining_seconds must not be negative")

        provenance_raw = data.get("provenance") or {}
        if not isinstance(provenance_raw, Mapping):
            raise ContractError("provenance must be an object")

        return cls(
            tenant=require_identifier(data.get("tenant"), "tenant"),
            environment=require_text(
                data.get("environment"), "environment", max_length=32
            ).upper(),
            mission_id=_path_or_body(mission_id, "mission_id"),
            step_id=_path_or_body(step_id, "step_id"),
            expected_revision=require_revision(data.get("expected_revision")),
            idempotency_key=require_identifier(
                data.get("idempotency_key"), "idempotency_key"
            ),
            state=require_state(data.get("state")),
            role=require_role(data.get("role")),
            session_id=_optional_text("session_id", max_length=200),
            sha=require_sha(data["sha"]) if data.get("sha") is not None else None,
            next_action=_optional_text("next_action", max_length=512),
            budget_remaining_seconds=budget,
            evidence_refs=require_evidence_refs(data.get("evidence_refs")),
            lot=_optional_text("lot", max_length=200),
            attempt=attempt,
            native_ref=require_text(
                data.get("native_ref"), "native_ref", max_length=1024
            ),
            observed_at=_optional_text("observed_at", max_length=64),
            publisher=_optional_text("publisher", max_length=200),
            provenance=dict(provenance_raw),
        )


def negotiate_version(requested: str | None) -> str:
    """Return the contract version to answer with.

    An absent header means "the current version". An unknown version is
    refused: the API never silently coerces a client onto another contract.
    """
    if requested is None or not str(requested).strip():
        return API_VERSION
    wanted = str(requested).strip()
    if wanted in SUPPORTED_API_VERSIONS:
        return wanted
    raise ContractError(
        "unsupported contract version: this service speaks "
        + ", ".join(SUPPORTED_API_VERSIONS),
        code=ERR_INVALID_REQUEST,
        details={"supported": list(SUPPORTED_API_VERSIONS)},
    )


def contract_descriptor() -> dict[str, Any]:
    """Machine-readable description of the contract (served by ``/v1/contract``)."""
    return {
        "api_version": API_VERSION,
        "api_major": API_MAJOR,
        "supported_versions": list(SUPPORTED_API_VERSIONS),
        "environments": list(ENVIRONMENTS),
        "checkpoint_states": list(CHECKPOINT_STATES),
        "checkpoint_roles": list(CHECKPOINT_ROLES),
        "checkpoint_required_fields": list(CHECKPOINT_REQUIRED_FIELDS),
        "checkpoint_optional_fields": list(CHECKPOINT_OPTIONAL_FIELDS),
        "error_codes": list(ERROR_CODES),
        "error_status": dict(ERROR_STATUS),
        "endpoints": {
            "health": "GET /v1/health",
            "contract": "GET /v1/contract",
            "current": "GET /v1/checkpoints/{mission_id}/{step_id}",
            "publish": "POST /v1/checkpoints/{mission_id}/{step_id}",
            "history": "GET /v1/checkpoints/{mission_id}/{step_id}/revisions",
            "revision": (
                "GET /v1/checkpoints/{mission_id}/{step_id}/revisions/{revision}"
            ),
            "revision_by_id": "GET /v1/revisions/{revision_id}",
            "evidence_by_id": "GET /v1/evidence/{evidence_id}",
        },
    }
