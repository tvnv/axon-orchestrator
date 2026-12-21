"""Client of the Evidence Store API v1.

The client is written against the **v1.0** contract and is the piece used
by the CLI, by the Stabilizer and by any other consumer of the stable
address.  It is deliberately written as a *legacy* client: it reads only the
fields declared by ``CHECKPOINT_REQUIRED_FIELDS`` and ignores everything
else.  An additive evolution of the server (a new optional field, a new
endpoint) therefore cannot break it — which is exactly the compatibility
property #45 asks to be demonstrated.

The client speaks plain HTTP with the standard library, so it has no
dependency beyond Python.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from .contract import (
    API_VERSION,
    CHECKPOINT_REQUIRED_FIELDS,
    ERR_INTERNAL,
    ERR_UNAVAILABLE,
)

#: Fields a v1.0 client reads from a checkpoint answer.
LEGACY_CHECKPOINT_FIELDS = tuple(CHECKPOINT_REQUIRED_FIELDS)


class EvidenceStoreError(RuntimeError):
    """An error returned by the Evidence Store API."""

    def __init__(self, code: str, message: str, status: int | None = None,
                 details: Mapping[str, Any] | None = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.status = status
        self.details = dict(details or {})


@dataclass(frozen=True)
class Checkpoint:
    """A checkpoint revision, as read by a v1.0 client.

    Only the v1.0 fields are kept: an unknown field in the answer is
    ignored rather than surfaced, so the client keeps working against a
    newer server.
    """

    checkpoint_id: str
    mission_id: str
    step_id: str
    revision: int
    revision_id: str
    state: str
    role: str
    session_id: str | None
    sha: str | None
    next_action: str | None
    budget_remaining_seconds: float | None
    evidence_refs: list[dict[str, Any]]
    lot: str | None
    attempt: int | None
    observed_at: str | None
    published_at: str | None
    status: str | None

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> Checkpoint:
        """Build a checkpoint from an answer, ignoring unknown fields."""
        missing = [field for field in LEGACY_CHECKPOINT_FIELDS
                   if field not in payload]
        if missing:
            raise EvidenceStoreError(
                ERR_INTERNAL,
                "the answer does not carry the v1 fields " + ", ".join(missing),
            )
        return cls(
            checkpoint_id=str(payload["checkpoint_id"]),
            mission_id=str(payload["mission_id"]),
            step_id=str(payload["step_id"]),
            revision=int(payload["revision"]),
            revision_id=str(payload["revision_id"]),
            state=str(payload["state"]),
            role=str(payload["role"]),
            session_id=payload["session_id"],
            sha=payload["sha"],
            next_action=payload["next_action"],
            budget_remaining_seconds=payload["budget_remaining_seconds"],
            evidence_refs=list(payload["evidence_refs"] or []),
            lot=payload["lot"],
            attempt=payload["attempt"],
            observed_at=payload["observed_at"],
            published_at=payload["published_at"],
            status=payload["status"],
        )


class EvidenceStoreClient:
    """HTTP client of the Evidence Store API v1."""

    def __init__(self, base_url: str, *, timeout: float = 10.0,
                 api_version: str = API_VERSION):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.api_version = api_version

    # -- plumbing -----------------------------------------------------------
    def _request(self, method: str, path: str, *, query: Mapping[str, str] | None = None,
                 body: Mapping[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if query:
            url = f"{url}?{urlencode(query)}"
        data = None
        headers = {"Accept-Version": self.api_version}
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        request = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except HTTPError as exc:
            raw = exc.read().decode("utf-8", "replace")
            try:
                parsed = json.loads(raw or "{}")
            except json.JSONDecodeError:
                raise EvidenceStoreError(ERR_INTERNAL, raw or exc.reason,
                                         status=exc.code) from exc
            error = parsed.get("error") or {}
            raise EvidenceStoreError(
                str(error.get("code") or ERR_INTERNAL),
                str(error.get("message") or "request failed"),
                status=exc.code,
                details=error.get("details"),
            ) from exc
        except OSError as exc:
            raise EvidenceStoreError(ERR_UNAVAILABLE,
                                     f"the Evidence Store is unreachable: {exc}") from exc
        try:
            parsed = json.loads(raw or "{}")
        except json.JSONDecodeError as exc:
            raise EvidenceStoreError(ERR_INTERNAL, "the answer is not JSON") from exc
        if not isinstance(parsed, Mapping):
            raise EvidenceStoreError(ERR_INTERNAL, "the answer is not an object")
        return dict(parsed)

    # -- reads --------------------------------------------------------------
    def health(self) -> dict[str, Any]:
        return self._request("GET", "/v1/health")

    def contract(self) -> dict[str, Any]:
        return self._request("GET", "/v1/contract")

    def current(self, tenant: str, environment: str, mission_id: str,
                step_id: str) -> Checkpoint:
        """Read the current checkpoint in one call."""
        answer = self._request(
            "GET",
            f"/v1/checkpoints/{quote(mission_id, safe='')}/{quote(step_id, safe='')}",
            query={"tenant": tenant, "environment": environment},
        )
        return Checkpoint.from_payload(answer.get("checkpoint") or {})

    def revisions(self, tenant: str, environment: str, mission_id: str,
                  step_id: str) -> list[Checkpoint]:
        """Read every published revision of a checkpoint."""
        answer = self._request(
            "GET",
            f"/v1/checkpoints/{quote(mission_id, safe='')}/{quote(step_id, safe='')}"
            "/revisions",
            query={"tenant": tenant, "environment": environment},
        )
        return [Checkpoint.from_payload(item) for item in answer.get("revisions") or []]

    def revision(self, revision_id: str, *, tenant: str,
                 environment: str) -> Checkpoint:
        """Read one revision by its durable identifier."""
        answer = self._request(
            "GET", f"/v1/revisions/{quote(revision_id, safe='')}",
            query={"tenant": tenant, "environment": environment},
        )
        return Checkpoint.from_payload(answer.get("checkpoint") or {})

    def evidence(self, evidence_id: str, *, tenant: str,
                 environment: str) -> dict[str, Any]:
        """Read one proof by its durable identifier."""
        answer = self._request(
            "GET", f"/v1/evidence/{quote(evidence_id, safe='')}",
            query={"tenant": tenant, "environment": environment},
        )
        return dict(answer.get("evidence") or {})

    # -- write --------------------------------------------------------------
    def publish(self, tenant: str, environment: str, mission_id: str, step_id: str,
                *, expected_revision: int, idempotency_key: str, state: str,
                role: str, native_ref: str, **fields: Any) -> dict[str, Any]:
        """Publish one immutable checkpoint revision."""
        body: dict[str, Any] = {
            "tenant": tenant,
            "environment": environment,
            "expected_revision": expected_revision,
            "idempotency_key": idempotency_key,
            "state": state,
            "role": role,
            "native_ref": native_ref,
        }
        body.update({key: value for key, value in fields.items()
                     if value is not None})
        return self._request(
            "POST",
            f"/v1/checkpoints/{quote(mission_id, safe='')}/{quote(step_id, safe='')}",
            query={"tenant": tenant, "environment": environment},
            body=body,
        )

    # -- launch extension (additive v1, #45/#770/#792) ----------------------
    def register_launch(self, tenant: str, environment: str, launch_id: str, *,
                        idempotency_key: str, mission_id: str, state: str = "DECLARED",
                        **fields: Any) -> dict[str, Any]:
        body = {"tenant": tenant, "environment": environment, "launch_id": launch_id,
                "idempotency_key": idempotency_key, "mission_id": mission_id, "state": state}
        body.update(fields)
        return self._request("POST", "/v1/launches", query={"tenant": tenant, "environment": environment}, body=body)

    def get_launch(self, tenant: str, environment: str, launch_id: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/launches/{launch_id}", query={"tenant": tenant, "environment": environment})

    def list_launches(self, tenant: str, environment: str, **filters: Any) -> dict[str, Any]:
        query = {"tenant": tenant, "environment": environment}
        for k in ("launch_id", "mission_id", "state", "from", "to", "correlation_id", "limit"):
            if k in filters and filters[k] is not None:
                query[k] = str(filters[k])
        return self._request("GET", "/v1/launches", query=query)

    def record_launch_event(self, tenant: str, environment: str, launch_id: str, *,
                            idempotency_key: str, kind: str, payload: dict[str, Any] | None = None,
                            observed_at: str | None = None) -> dict[str, Any]:
        body = {"tenant": tenant, "environment": environment, "launch_id": launch_id,
                "idempotency_key": idempotency_key, "kind": kind, "payload": payload or {}}
        if observed_at is not None:
            body["observed_at"] = observed_at
        return self._request("POST", f"/v1/launches/{launch_id}/events",
                             query={"tenant": tenant, "environment": environment}, body=body)

    def get_launch_context(self, tenant: str, environment: str, launch_id: str, *, step_id: str | None = None) -> dict[str, Any]:
        query = {"tenant": tenant, "environment": environment}
        if step_id:
            query["step_id"] = step_id
        return self._request("GET", f"/v1/launches/{launch_id}/context", query=query)


__all__ = [
    "Checkpoint",
    "EvidenceStoreClient",
    "EvidenceStoreError",
    "LEGACY_CHECKPOINT_FIELDS",
]
