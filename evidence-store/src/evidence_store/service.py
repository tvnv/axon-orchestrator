"""HTTP surface of the Evidence Store API v1 (issue #45).

The service is a **dedicated NUC process**: it has its own systemd unit, its
own stable address and its own lifecycle, so it stays available while Axon
or the Gateway is restarted or updated.  A failure of the NUC makes the API
unavailable — that is the documented trade-off of the hosting decision.

Transport is plain HTTP/JSON on the loopback interface.  There is no
authentication at the transport level in v1: the service binds to
``127.0.0.1`` by default and the deployment is DEV-only.  The *scope*
separation (tenant/environment) is the canonical one, enforced by the
canonical store on every read and write.

Contract behaviour:

* the version is served by ``GET /v1/contract`` and echoed in every answer
  through ``X-Evidence-Contract-Version``;
* ``Accept-Version`` negotiates the answer version; an unsupported version
  is refused rather than coerced;
* errors use the stable vocabulary of :mod:`evidence_store.contract`
  (``not_found``, ``revision_conflict``, ``idempotency_conflict``,
  ``invalid_request``, ``unavailable``) with the HTTP status declared by
  the contract.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .contract import (
    API_VERSION,
    ERR_INTERNAL,
    ERR_INVALID_REQUEST,
    ERR_NOT_FOUND,
    ERR_UNAVAILABLE,
    ERROR_STATUS,
    ContractError,
    PublishRequest,
    LaunchRegisterRequest,
    LaunchEventRequest,
    contract_descriptor,
    negotiate_version,
)
from .store import CheckpointError, CheckpointStore

#: Default loopback address of the DEV service.
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8100


def _error_body(code: str, message: str, details: Mapping[str, Any] | None = None,
                api_version: str = API_VERSION) -> dict[str, Any]:
    body: dict[str, Any] = {
        "api_version": api_version,
        "error": {"code": code, "message": message},
    }
    if details:
        body["error"]["details"] = dict(details)
    return body


class EvidenceRequestHandler(BaseHTTPRequestHandler):
    """Routes the v1 endpoints onto the checkpoint store."""

    server_version = "evidence-store-api/1.0"
    protocol_version = "HTTP/1.1"

    # -- plumbing -----------------------------------------------------------
    @property
    def store(self) -> CheckpointStore:
        return self.server.store  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        # One line per request, without any body content.
        self.log_date_time_string()
        print(f"{self.address_string()} - {fmt % args}", flush=True)

    def _send(self, status: int, payload: Mapping[str, Any],
              api_version: str = API_VERSION) -> None:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                          default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Evidence-Contract-Version", api_version)
        self.end_headers()
        self.wfile.write(body)

    def _negotiate(self) -> str:
        requested = self.headers.get("Accept-Version")
        return negotiate_version(requested)

    def _scope(self, query: Mapping[str, list[str]]) -> tuple[str, str]:
        tenant = (query.get("tenant") or [""])[0]
        environment = (query.get("environment") or [""])[0]
        if not tenant or not environment:
            raise ContractError("tenant and environment are required")
        return tenant, environment

    def _fail(self, code: str, message: str,
              details: Mapping[str, Any] | None = None,
              api_version: str = API_VERSION) -> None:
        """Answer with the status the contract declares for that code.

        The status is never hard-coded here: it comes from the contract
        table, so the HTTP surface cannot drift from the contract.
        """
        self._send(ERROR_STATUS.get(code, 500),
                   _error_body(code, message, details, api_version), api_version)

    def _fail_from_exception(self, exc: Exception,
                             api_version: str = API_VERSION) -> None:
        """Map any exception to a stable code and its declared status."""
        if isinstance(exc, ContractError):
            self._fail(exc.code, str(exc), exc.details, api_version)
            return
        if isinstance(exc, CheckpointError):
            self._fail(exc.code, str(exc), exc.details, api_version)
            return
        # The canonical contract error is a plain ValueError: an invalid
        # scope or a secret-shaped identifier is a *client* fault, not a
        # server fault.
        canonical_error = getattr(self.store, "_contract", None)
        contract_error = getattr(canonical_error, "EvidenceContractError", None)
        if contract_error is not None and isinstance(exc, contract_error):
            self._fail(ERR_INVALID_REQUEST, str(exc), None, api_version)
            return
        # A locked or busy store is an availability fault, and the contract
        # declares `unavailable` for exactly that.  Any other database fault
        # is permanent and stays an internal error: reporting it as retryable
        # would invite an endless retry loop.
        if isinstance(exc, sqlite3.OperationalError):
            text = str(exc).lower()
            if "locked" in text or "busy" in text:
                self._fail(ERR_UNAVAILABLE, "the Evidence Store is unavailable",
                           None, api_version)
            else:
                self._fail(ERR_INTERNAL, type(exc).__name__, None, api_version)
            return
        self._fail(ERR_INTERNAL, type(exc).__name__, None, api_version)

    # -- verbs --------------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802 - http.server API
        try:
            api_version = self._negotiate()
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            path = unquote(parsed.path).rstrip("/")
            if path == "/v1/health":
                self._send(200, {
                    "api_version": api_version,
                    "status": "ok",
                    "canonical": self.store.canonical_pin,
                }, api_version)
                return
            if path == "/v1/contract":
                self._send(200, contract_descriptor(), api_version)
                return
            parts = [part for part in path.split("/") if part]
            if len(parts) >= 4 and parts[0] == "v1" and parts[1] == "checkpoints":
                tenant, environment = self._scope(query)
                mission_id, step_id = parts[2], parts[3]
                if len(parts) == 4:
                    checkpoint = self.store.current(tenant, environment, mission_id,
                                                   step_id)
                    self._send(200, {"api_version": api_version,
                                     "checkpoint": checkpoint}, api_version)
                    return
                if len(parts) == 5 and parts[4] == "revisions":
                    revisions = self.store.revisions(tenant, environment, mission_id,
                                                     step_id)
                    self._send(200, {"api_version": api_version,
                                     "revisions": revisions}, api_version)
                    return
            if len(parts) == 3 and parts[0] == "v1" and parts[1] == "revisions":
                tenant, environment = self._scope(query)
                revision = self.store.revision_by_uid(parts[2], tenant=tenant,
                                                      environment=environment)
                self._send(200, {"api_version": api_version,
                                 "checkpoint": revision}, api_version)
                return
            if len(parts) == 3 and parts[0] == "v1" and parts[1] == "evidence":
                tenant, environment = self._scope(query)
                proof = self.store.proof_by_uid(parts[2], tenant=tenant,
                                                environment=environment)
                self._send(200, {"api_version": api_version, "evidence": proof},
                           api_version)
                return
            # Launch discovery / context (additive v1 extension, #45/#770/#792)
            if len(parts) >= 2 and parts[0] == "v1" and parts[1] == "launches":
                tenant, environment = self._scope(query)
                if len(parts) == 2:
                    result = self.store.list_launches(
                        tenant, environment,
                        launch_id=(query.get("launch_id") or [None])[0],
                        mission_id=(query.get("mission_id") or [None])[0],
                        state=(query.get("state") or [None])[0],
                        from_ts=(query.get("from") or [None])[0],
                        to_ts=(query.get("to") or [None])[0],
                        correlation_id=(query.get("correlation_id") or [None])[0],
                        limit=int((query.get("limit") or ["50"])[0]),
                    )
                    self._send(200, {"api_version": api_version, **result}, api_version)
                    return
                launch_id = parts[2]
                if len(parts) == 3:
                    launch = self.store.get_launch(tenant, environment, launch_id)
                    self._send(200, {"api_version": api_version, "launch": launch}, api_version)
                    return
                if len(parts) == 4 and parts[3] == "context":
                    context = self.store.get_launch_context(
                        tenant, environment, launch_id,
                        step_id=(query.get("step_id") or [None])[0],
                    )
                    self._send(200, {"api_version": api_version, **context}, api_version)
                    return
                if len(parts) == 4 and parts[3] == "events":
                    events = self.store.list_launch_events(tenant, environment, launch_id,
                                                           limit=int((query.get("limit") or ["200"])[0]))
                    self._send(200, {"api_version": api_version, "launch_id": launch_id, "events": events}, api_version)
                    return
            self._send(404, _error_body(ERR_NOT_FOUND, "unknown endpoint",
                                        {"path": path}, api_version), api_version)
        except Exception as exc:  # noqa: BLE001 - every fault has a stable code
            self._fail_from_exception(exc)

    def do_POST(self) -> None:  # noqa: N802 - http.server API
        try:
            api_version = self._negotiate()
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            path = unquote(parsed.path).rstrip("/")
            parts = [part for part in path.split("/") if part]
            # Launch registration / events (additive v1 extension, #45/#770/#792)
            if len(parts) >= 2 and parts[0] == "v1" and parts[1] == "launches":
                tenant, environment = self._scope(query)
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b"{}"
                try:
                    payload = json.loads(raw.decode("utf-8") or "{}")
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ContractError("request body must be valid JSON") from exc
                if not isinstance(payload, Mapping):
                    raise ContractError("request body must be a JSON object")
                body = dict(payload)
                for name, scoped in (("tenant", tenant), ("environment", environment)):
                    if name in body and str(body[name]) != scoped:
                        raise ContractError(f"{name} in the request body does not match the request scope")
                body.setdefault("tenant", tenant)
                body.setdefault("environment", environment)
                if len(parts) == 2:
                    req = LaunchRegisterRequest.from_mapping(body)
                    result = self.store.register_launch(req)
                    self._send(201 if not result.get("replayed") else 200,
                               {"api_version": api_version, "launch": result, "replayed": bool(result.get("replayed"))}, api_version)
                    return
                if len(parts) == 4 and parts[3] == "events":
                    req = LaunchEventRequest.from_mapping(body, launch_id=parts[2])
                    result = self.store.record_launch_event(req)
                    self._send(201 if not result.get("replayed") else 200,
                               {"api_version": api_version, **result}, api_version)
                    return
                self._send(404, _error_body(ERR_NOT_FOUND, "unknown endpoint", {"path": path}, api_version), api_version)
                return

            if not (len(parts) == 4 and parts[0] == "v1" and parts[1] == "checkpoints"):
                self._send(404, _error_body(ERR_NOT_FOUND, "unknown endpoint",
                                            {"path": path}, api_version), api_version)
                return
            tenant, environment = self._scope(query)
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8") or "{}")
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ContractError("request body must be valid JSON") from exc
            if not isinstance(payload, Mapping):
                raise ContractError("request body must be a JSON object")
            body = dict(payload)
            # The scope must not be ambiguous: a body that disagrees with
            # the query scope is refused rather than silently resolved in
            # favour of one of them.
            for name, scoped in (("tenant", tenant), ("environment", environment)):
                if name in body and str(body[name]) != scoped:
                    raise ContractError(
                        f"{name} in the request body does not match the "
                        "request scope"
                    )
            body.setdefault("tenant", tenant)
            body.setdefault("environment", environment)
            request = PublishRequest.from_mapping(body, mission_id=parts[2],
                                                   step_id=parts[3])
            result = self.store.publish(request)
            self._send(201, {
                "api_version": api_version,
                "revision": result.revision,
                "revision_id": result.record_uid,
                "replayed": result.replayed,
                "checkpoint": result.checkpoint,
            }, api_version)
        except Exception as exc:  # noqa: BLE001 - every fault has a stable code
            self._fail_from_exception(exc)


class EvidenceStoreServer(ThreadingHTTPServer):
    """Threaded HTTP server bound to the checkpoint store."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], store: CheckpointStore):
        super().__init__(address, EvidenceRequestHandler)
        self.store = store


def serve(store: CheckpointStore, *, host: str = DEFAULT_HOST,
          port: int = DEFAULT_PORT) -> EvidenceStoreServer:
    """Start the API on ``host:port`` (the stable address of the service)."""
    return EvidenceStoreServer((host, port), store)


def serve_forever(store: CheckpointStore, *, host: str = DEFAULT_HOST,
                   port: int = DEFAULT_PORT) -> None:
    """Run the API until interrupted (the body of the systemd unit)."""
    server = serve(store, host=host, port=port)
    host, port = server.server_address[:2]
    print(f"evidence-store-api v{API_VERSION} listening on {host}:{port}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        store.close()


__all__ = [
    "DEFAULT_HOST",
    "DEFAULT_PORT",
    "EvidenceRequestHandler",
    "EvidenceStoreServer",
    "serve",
    "serve_forever",
]
