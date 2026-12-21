"""Checkpoint projection over the canonical Evidence Store (v1 API).

The Evidence Store API v1 is a *transport* over the canonical evidence layer
of ``tvnv/axon-execution-mcp#770``.  It does not keep a second copy of
anything: every fact it publishes is a canonical ``evidence_record`` row and
every proof it serves is read back from the same canonical table.

What the API adds on top of the canonical layer is the *checkpoint* protocol
required by #45:

* a checkpoint is identified by ``(tenant, environment, mission_id, step_id)``;
* publishing appends an **immutable revision** — a revision is never
  updated, only superseded;
* the publication carries an **expected revision** and is refused when it
  does not match the current head, so a late write can never overwrite the
  current revision;
* the publication carries an **idempotency key**: replaying the same request
  with the same key returns the same result and creates no second revision;
* the current checkpoint is read in **one call**.

Atomicity.  The compare-and-swap is a single SQLite transaction on the
canonical connection: the head is read, the expected revision is compared
and the canonical row is appended inside the same ``BEGIN IMMEDIATE``
transaction.  SQLite serialises writers on the file, so two publishers racing
for the same revision cannot both succeed — the loser observes the advanced
head and is refused.

The transaction uses the canonical *store* primitives (the canonical insert
path, the canonical contract record type and its normalisation) and the
canonical *schema*: the API adds exactly one table of its own
(``evidence_checkpoint_claim``) which holds the idempotency mapping and the
audit trail of the API's own publications.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .canonical import assert_canonical_capabilities, load_canonical
from .contract import (
    ERR_IDEMPOTENCY_CONFLICT,
    ERR_INTERNAL,
    ERR_INVALID_REQUEST,
    ERR_NOT_FOUND,
    ERR_REVISION_CONFLICT,
    PublishRequest,
)

#: Canonical connector identity of the API itself.
SOURCE = "evidence-store-api"
SOURCE_KIND = "checkpoint"
#: Canonical evidence kind of a published checkpoint revision.
KIND = "execution"

_CLAIM_SCHEMA = """
CREATE TABLE IF NOT EXISTS evidence_checkpoint_claim (
  tenant TEXT NOT NULL,
  environment TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  checkpoint_key TEXT NOT NULL,
  revision INTEGER NOT NULL,
  request_digest TEXT NOT NULL,
  record_uid TEXT,
  owns_revision INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (tenant, environment, idempotency_key)
);
"""


class CheckpointError(RuntimeError):
    """Base error of the checkpoint layer; carries a stable contract code."""

    def __init__(self, message: str, *, code: str,
                 details: Mapping[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.details = dict(details or {})


class CheckpointNotFound(CheckpointError):
    def __init__(self, message: str, **kwargs: Any):
        super().__init__(message, code=ERR_NOT_FOUND, **kwargs)


class RevisionConflict(CheckpointError):
    def __init__(self, message: str, **kwargs: Any):
        super().__init__(message, code=ERR_REVISION_CONFLICT, **kwargs)


class IdempotencyConflict(CheckpointError):
    def __init__(self, message: str, **kwargs: Any):
        super().__init__(message, code=ERR_IDEMPOTENCY_CONFLICT, **kwargs)


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      default=str)


def _sha256_hex(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def checkpoint_key(mission_id: str, step_id: str) -> str:
    """The canonical logical key of a checkpoint."""
    return f"checkpoint:{mission_id}:{step_id}"


def request_digest(request: PublishRequest) -> str:
    """Digest of the *semantic* content of a publication request."""
    return _sha256_hex({
        "tenant": request.tenant,
        "environment": request.environment,
        "mission_id": request.mission_id,
        "step_id": request.step_id,
        "expected_revision": request.expected_revision,
        "state": request.state,
        "role": request.role,
        "session_id": request.session_id,
        "sha": request.sha,
        "next_action": request.next_action,
        "budget_remaining_seconds": request.budget_remaining_seconds,
        "evidence_refs": request.evidence_refs,
        "lot": request.lot,
        "attempt": request.attempt,
        "native_ref": request.native_ref,
        "observed_at": request.observed_at,
        "publisher": request.publisher,
    })


@dataclass(frozen=True)
class PublishResult:
    """Outcome of a publication."""

    revision: int
    record_uid: str
    checkpoint: dict[str, Any]
    replayed: bool


class CheckpointStore:
    """Checkpoint protocol over the canonical evidence store.

    The canonical layer is reached through its own API: the contract module
    (record type, normalisation, redaction, canonical JSON) and the store
    module (schema, insert path, read queries).  The canonical revision is
    the durable identifier of a checkpoint revision and the canonical
    ``record_uid`` is the durable identifier of a proof.
    """

    def __init__(self, path: str, *, canonical_root: str | None = None,
                 open_retries: int = 5, open_retry_delay: float = 0.4):
        self._pin = load_canonical(canonical_root)
        store_module, contract_module = assert_canonical_capabilities(self._pin)
        self._store_module = store_module
        self._contract = contract_module
        # Opening the canonical store sets the journal mode, which needs a
        # write lock on the file: two processes opening the same database at
        # the same time can collide.  The retry keeps the service startable
        # when another process holds the lock for a moment.
        self._store = self._open_store(store_module, path, open_retries,
                                       open_retry_delay)
        self._ensure_claim_table()

    @staticmethod
    def _open_store(store_module: Any, path: str, retries: int,
                    delay: float) -> Any:
        """Open the canonical store, retrying while the file is locked."""
        last_error: sqlite3.OperationalError | None = None
        for _ in range(max(1, retries)):
            try:
                return store_module.EvidenceStore(path)
            except sqlite3.OperationalError as exc:
                last_error = exc
                if "locked" not in str(exc) and "busy" not in str(exc):
                    raise
                time.sleep(delay)
        raise last_error  # pragma: no cover - defensive

    # -- lifecycle ----------------------------------------------------------
    def close(self) -> None:
        self._store.close()

    def __enter__(self) -> CheckpointStore:
        return self

    def __exit__(self, *exc: object) -> bool:
        self.close()
        return False

    @property
    def canonical_pin(self) -> dict[str, str]:
        return self._pin.describe()

    def _ensure_claim_table(self) -> None:
        """Create the API's own table inside the canonical database file.

        The table is created when it is missing and *migrated* when an older
        shape is found: ``CREATE TABLE IF NOT EXISTS`` would silently keep a
        stale table, and the partial unique index below would then fail on a
        column that does not exist.
        """
        connection = self._store._conn  # noqa: SLF001 - canonical store family
        with self._store._lock:  # noqa: SLF001 - canonical store family
            connection.executescript(_CLAIM_SCHEMA)
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(evidence_checkpoint_claim)").fetchall()
            }
            if "owns_revision" not in columns:
                # An older shape of the table: a claim that owned its
                # revision is one that carries a durable identifier.  Several
                # idempotency keys can map onto the SAME revision — the
                # canonical deduplication case — but a revision has only ONE
                # owner: the claim that created it, which is by construction
                # the first one written for that revision.  Marking every
                # claim as owner would make the partial UNIQUE index below
                # refuse the table, and the service would not start on a
                # legacy database that ever recorded a duplicate.
                connection.execute(
                    "ALTER TABLE evidence_checkpoint_claim "
                    "ADD COLUMN owns_revision INTEGER NOT NULL DEFAULT 0"
                )
                connection.execute(
                    "UPDATE evidence_checkpoint_claim SET owns_revision = 1 "
                    "WHERE record_uid IS NOT NULL AND rowid IN ("
                    "  SELECT MIN(rowid) FROM evidence_checkpoint_claim "
                    "  WHERE record_uid IS NOT NULL "
                    "  GROUP BY tenant, environment, checkpoint_key, revision)"
                )
            if "state" in columns:
                # The former lifecycle marker is superseded by `owns_revision`.
                connection.execute(
                    "ALTER TABLE evidence_checkpoint_claim DROP COLUMN state"
                )
            # One claim *owns* a given revision of a checkpoint.  The
            # constraint is partial: a claim that merely maps an idempotency
            # key onto an already-owned revision (the canonical content dedup
            # case) does not own it, and must not be refused.
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS evidence_checkpoint_claim_owner "
                "ON evidence_checkpoint_claim"
                "(tenant, environment, checkpoint_key, revision) "
                "WHERE owns_revision = 1"
            )
            connection.commit()

    # -- canonical helpers --------------------------------------------------
    def _scope(self, tenant: str, environment: str) -> tuple[str, str]:
        """Canonicalise the scope of a read or a write.

        ``tenant`` and ``environment`` are structural identifiers: they are
        part of the record key, of the claim key and of every lookup.  The
        canonical R3 rule therefore applies to them — the very same helper
        the canonical record path uses — so a secret-shaped value is refused
        *before* persistence instead of being stored.
        """
        contract = self._contract
        try:
            tenant = contract.canonical_tenant(tenant)
            environment = contract.canonical_environment(environment)
            self._ensure_safe_identifier("tenant", tenant)
            self._ensure_safe_identifier("environment", environment)
        except contract.EvidenceContractError as exc:
            raise CheckpointError(str(exc), code=ERR_INVALID_REQUEST) from None
        return tenant, environment

    def _now(self) -> str:
        return self._contract.utc_now()

    def _normalize_record(self, request: PublishRequest, observed_at: str,
                          revision: int) -> Any:
        """Build the canonical record of a checkpoint revision."""
        contract = self._contract
        payload = {
            "state": request.state,
            "role": request.role,
            "session_id": request.session_id,
            "sha": request.sha,
            "next_action": request.next_action,
            "budget_remaining_seconds": request.budget_remaining_seconds,
            "evidence_refs": request.evidence_refs,
            "lot": request.lot,
            "attempt": request.attempt,
            "mission_id": request.mission_id,
            "step_id": request.step_id,
        }
        provenance = {
            "publisher": request.publisher,
            "idempotency_key": request.idempotency_key,
            "request_digest": request_digest(request),
            "contract_version": contract.CONTRACT_VERSION,
            "published_via": "evidence-store-api/v1",
        }
        if request.provenance:
            provenance.update(request.provenance)
        record = contract.EvidenceRecord(
            tenant=request.tenant,
            environment=request.environment,
            source=SOURCE,
            source_kind=SOURCE_KIND,
            kind=KIND,
            source_record_id=f"{request.mission_id}:{request.step_id}",
            logical_key=checkpoint_key(request.mission_id, request.step_id),
            observed_at=observed_at,
            native_ref=request.native_ref,
            # A published checkpoint is a *declaration* of the resuming point:
            # the API records what the publisher asserts, it never promotes a
            # declaration to a verified fact (canonical contract rule).
            status=contract.DECLARED,
            payload=payload,
            correlation={
                "mission_id": request.mission_id,
                "step_id": request.step_id,
                "sha": request.sha,
            },
            provenance=provenance,
            revision=revision,
        )
        return record.normalized()

    # -- reads --------------------------------------------------------------
    def _history(self, tenant: str, environment: str, key: str) -> list[dict[str, Any]]:
        tenant, environment = self._scope(tenant, environment)
        return self._store.history(tenant, environment, logical_key=key)

    def _record_key(self, tenant: str, environment: str, mission_id: str,
                    step_id: str) -> str:
        """The canonical record key of a checkpoint.

        It mirrors the canonical ``EvidenceRecord.record_key`` computation so
        that the revision chain the API compares against is *exactly* the
        chain the canonical store maintains.
        """
        tenant, environment = self._scope(tenant, environment)
        return "|".join((tenant, environment, SOURCE, KIND,
                         f"{mission_id}:{step_id}"))

    def current(self, tenant: str, environment: str, mission_id: str,
                step_id: str) -> dict[str, Any]:
        """Return the current checkpoint in one call.

        Raises :class:`CheckpointNotFound` when the checkpoint has never been
        published.
        """
        key = checkpoint_key(mission_id, step_id)
        rows = self._history(tenant, environment, key)
        if not rows:
            raise CheckpointNotFound(
                f"no checkpoint published for mission {mission_id!r} step {step_id!r}"
            )
        head = max(rows, key=lambda row: int(row["revision"]))
        return self._view(head)

    def revisions(self, tenant: str, environment: str, mission_id: str,
                  step_id: str) -> list[dict[str, Any]]:
        """Every published revision, oldest first."""
        key = checkpoint_key(mission_id, step_id)
        rows = self._history(tenant, environment, key)
        return [self._view(row)
                for row in sorted(rows, key=lambda row: int(row["revision"]))]

    def record_by_uid(self, record_uid: str, *, tenant: str | None = None,
                      environment: str | None = None) -> dict[str, Any] | None:
        """Read a canonical record (revision *or* proof) by durable identifier.

        ``record_uid`` is the canonical primary key: a content-derived
        identifier that survives a migration of the store because it does not
        depend on any physical location.
        """
        connection = self._store._conn  # noqa: SLF001 - canonical store family
        with self._store._lock:  # noqa: SLF001 - canonical store family
            row = connection.execute(
                "SELECT * FROM evidence_record WHERE record_uid = ?", (record_uid,)
            ).fetchone()
        if row is None:
            return None
        data = dict(row)
        if tenant is not None and environment is not None:
            scope_tenant, scope_environment = self._scope(tenant, environment)
            if (data.get("tenant"), data.get("environment")) != (scope_tenant,
                                                                scope_environment):
                return None
        for column in ("correlation_json", "provenance_json", "payload_json",
                       "redactions_json"):
            if column in data:
                data[column.removesuffix("_json")] = json.loads(data.pop(column))
        return data

    def revision_by_uid(self, record_uid: str, *, tenant: str | None = None,
                        environment: str | None = None) -> dict[str, Any]:
        """Read a published checkpoint revision by its durable identifier."""
        row = self.record_by_uid(record_uid, tenant=tenant, environment=environment)
        if row is None:
            raise CheckpointNotFound(f"no revision with identifier {record_uid!r}")
        if str(row.get("source")) != SOURCE:
            raise CheckpointNotFound(
                f"{record_uid!r} is not a checkpoint revision of the Evidence Store API"
            )
        return self._view(row)

    def proof_by_uid(self, record_uid: str, *, tenant: str | None = None,
                     environment: str | None = None) -> dict[str, Any]:
        """Read a canonical proof by its durable identifier."""
        row = self.record_by_uid(record_uid, tenant=tenant, environment=environment)
        if row is None:
            raise CheckpointNotFound(f"no evidence with identifier {record_uid!r}")
        return row

    def _view(self, row: Mapping[str, Any]) -> dict[str, Any]:
        payload = dict(row.get("payload") or {})
        provenance = dict(row.get("provenance") or {})
        correlation = dict(row.get("correlation") or {})
        return {
            "checkpoint_id": str(row.get("record_uid")),
            "mission_id": payload.get("mission_id") or correlation.get("mission_id"),
            "step_id": payload.get("step_id") or correlation.get("step_id"),
            "revision": int(row.get("revision") or 0),
            "revision_id": str(row.get("record_uid")),
            "state": payload.get("state"),
            "role": payload.get("role"),
            "session_id": payload.get("session_id"),
            "sha": payload.get("sha"),
            "next_action": payload.get("next_action"),
            "budget_remaining_seconds": payload.get("budget_remaining_seconds"),
            "evidence_refs": payload.get("evidence_refs") or [],
            "lot": payload.get("lot"),
            "attempt": payload.get("attempt"),
            "observed_at": row.get("observed_at"),
            "published_at": row.get("ingested_at"),
            "status": row.get("status"),
            "native_ref": row.get("native_ref"),
            "fingerprint": row.get("fingerprint"),
            "publisher": provenance.get("publisher"),
            "provenance": provenance,
        }

    # -- publication --------------------------------------------------------
    def publish(self, request: PublishRequest) -> PublishResult:
        """Publish an immutable checkpoint revision.

        The revision is appended, never updated.  A publication whose
        ``expected_revision`` is not the current head is refused, and the
        refusal writes nothing.
        """
        tenant, environment = self._scope(request.tenant, request.environment)
        key = checkpoint_key(request.mission_id, request.step_id)
        digest = request_digest(request)
        connection = self._store._conn  # noqa: SLF001 - canonical store family
        # The idempotency key is a *structural* identifier: it is the primary
        # key of the claim table and the lookup key of the publication.  It
        # is therefore validated with the canonical R3 rule — the very same
        # helper the canonical record path uses — so a secret-shaped value is
        # refused before persistence instead of being stored.
        try:
            self._ensure_safe_identifier("idempotency_key", request.idempotency_key)
        except self._contract.EvidenceContractError as exc:
            raise CheckpointError(str(exc), code=ERR_INVALID_REQUEST) from None

        with self._store._lock:  # noqa: SLF001 - canonical store family
            # An idempotency replay is answered from the claim table, before
            # the compare-and-swap: the replay of a published request carries
            # the *original* expected revision, which is by definition not
            # the current head any more.
            claim = self._claim(tenant, environment, request.idempotency_key)
            if claim is not None:
                replay = self._replay(claim, digest, request)
                if replay is not None:
                    return replay

            try:
                # One transaction covers the compare-and-swap *and* the
                # append: the head cannot move between the comparison and the
                # write, and the claim and the record are committed together.
                # BEGIN IMMEDIATE takes the write lock of the database file,
                # so a concurrent publisher is serialised here, not after.
                connection.execute("BEGIN IMMEDIATE")
                # The claim is re-read INSIDE the transaction: a publisher in
                # another process may have committed the very same request
                # while this one was waiting for the write lock.  Re-reading
                # here makes the idempotent replay hold across processes, and
                # not only within one process.
                claim = self._claim(tenant, environment, request.idempotency_key)
                if claim is not None:
                    connection.rollback()
                    replay = self._replay(claim, digest, request)
                    if replay is not None:
                        return replay
                    raise IdempotencyConflict(
                        "idempotency key was already used with a different request"
                    )
                head = self._head_revision(tenant, environment, request.mission_id,
                                           request.step_id)
                if head != request.expected_revision:
                    connection.rollback()
                    raise RevisionConflict(
                        "expected revision does not match the current "
                        "checkpoint revision",
                        details={"expected": request.expected_revision,
                                 "current": head},
                    )
                observed_at = self._contract.normalize_timestamp(
                    request.observed_at or self._now())
                record = self._normalize_record(request, observed_at,
                                                head + 1)
                stored_revision, outcome = self._store._insert_record(record)
                record_uid = record.record_uid(stored_revision)
                # A publication that the canonical store recognised as a
                # duplicate did NOT create a revision: it maps its key onto
                # the revision that already exists, and owns nothing.
                owns_revision = 1 if outcome == "inserted" else 0
                self._write_claim(tenant, environment, request.idempotency_key, key,
                                  stored_revision, digest, record_uid,
                                  created_at=observed_at,
                                  owns_revision=owns_revision)
                # The publication is mirrored into the canonical ingest
                # ledger, in the same transaction: a consumer of the canonical
                # store sees the API's publications in its own audit trail.
                self._write_ingest_ledger(tenant, environment, stored_revision,
                                          outcome, observed_at,
                                          idempotency_key=request.idempotency_key)
                connection.commit()
            except Exception:
                try:
                    connection.rollback()
                except sqlite3.Error:
                    pass
                raise

        row = self.record_by_uid(record_uid)
        if row is None:  # pragma: no cover - defensive, the row was committed
            raise CheckpointError(
                "the canonical store did not retain the published revision",
                code=ERR_INVALID_REQUEST,
            )
        return PublishResult(
            revision=stored_revision,
            record_uid=record_uid,
            checkpoint=self._view(row),
            replayed=(outcome == "duplicate"),
        )

    def _replay(self, claim: Mapping[str, Any],
                digest: str, request: PublishRequest) -> PublishResult | None:
        """The result of an idempotent replay, or ``None`` when there is none.

        A claim whose request digest differs is a *conflict*, not a replay:
        the caller reused the key for another request.
        """
        if claim["request_digest"] != digest:
            raise IdempotencyConflict(
                "idempotency key was already used with a different request"
            )
        if not claim["record_uid"]:
            return None
        row = self.record_by_uid(str(claim["record_uid"]))
        if row is None:  # pragma: no cover - defensive
            raise CheckpointError(
                "the canonical store did not retain the published revision",
                code=ERR_INVALID_REQUEST,
            )
        expected_key = self._record_key(
            request.tenant, request.environment, request.mission_id, request.step_id,
        )
        if (row["record_key"] != expected_key
                or row["logical_key"] != claim["checkpoint_key"]
                or row["revision"] != claim["revision"]):
            raise CheckpointError(
                "the idempotency claim does not match its checkpoint revision",
                code=ERR_INTERNAL,
            )
        return PublishResult(
            revision=int(claim["revision"]),
            record_uid=str(claim["record_uid"]),
            checkpoint=self._view(row),
            replayed=True,
        )

    def _head_revision(self, tenant: str, environment: str, mission_id: str,
                       step_id: str) -> int:
        """The current revision of a checkpoint.

        The head is computed on the canonical *record key*, exactly the way
        the canonical store computes the revision of a record chain, so the
        compare-and-swap compares like with like.
        """
        tenant, environment = self._scope(tenant, environment)
        record_key = self._record_key(tenant, environment, mission_id, step_id)
        rows = self._store.history(tenant, environment, record_key=record_key)
        if not rows:
            return 0
        return max(int(row["revision"]) for row in rows)

    # -- claim table --------------------------------------------------------
    def _ensure_safe_identifier(self, field_name: str, value: str) -> str:
        """Apply the canonical structural-identifier rule (R3).

        The API reuses the canonical helper instead of re-implementing the
        rule: the record path and the idempotency path can therefore never
        diverge on what "secret-shaped" means.  The message names the field
        only, never the value.
        """
        contract = self._contract
        ensure = getattr(contract, "ensure_safe_structural_identifier", None)
        if ensure is None:  # pragma: no cover - pinned canonical layer
            raise CheckpointError(
                "the canonical contract does not expose the structural "
                "identifier validation",
                code=ERR_INVALID_REQUEST,
            )
        return ensure(field_name, value)

    def _claim(self, tenant: str, environment: str,
               idempotency_key: str) -> dict[str, Any] | None:
        connection = self._store._conn  # noqa: SLF001 - canonical store family
        row = connection.execute(
            "SELECT * FROM evidence_checkpoint_claim "
            "WHERE tenant=? AND environment=? AND idempotency_key=?",
            (tenant, environment, idempotency_key),
        ).fetchone()
        return dict(row) if row is not None else None

    def _write_ingest_ledger(self, tenant: str, environment: str, revision: int,
                             outcome: str, observed_at: str,
                             *, idempotency_key: str) -> None:
        """Mirror the publication into the canonical ingest ledger.

        The canonical store keeps a durable ledger of its ingestions
        (``ingest_run``).  The API writes its revisions through the canonical
        append primitive rather than through the canonical batch ingestion,
        because a batch ingestion cannot express the compare-and-swap the
        checkpoint protocol requires.  The ledger is therefore written here,
        inside the very same transaction as the revision, so that a consumer
        of the canonical store sees the API's publications in its own audit
        trail and never observes a row without its ledger entry.
        """
        connection = self._store._conn  # noqa: SLF001 - canonical store family
        now = self._now()
        connection.execute(
            "INSERT INTO ingest_run(ingest_id, tenant, environment, sources_json, "
            "mode, cursor_before_json, cursor_after_json, received_count, "
            "inserted_count, duplicate_count, rejected_count, started_at, "
            "completed_at, status, detail_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "ing_" + _sha256_hex([tenant, environment, idempotency_key,
                                       revision, observed_at]),
                tenant,
                environment,
                _canonical_json([SOURCE]),
                "INCREMENTAL",
                _canonical_json({}),
                _canonical_json({}),
                1,
                1 if outcome == "inserted" else 0,
                0 if outcome == "inserted" else 1,
                0,
                observed_at,
                now,
                "OK" if outcome == "inserted" else "PARTIAL",
                _canonical_json({"source": SOURCE, "revision": revision,
                                 "outcome": outcome}),
            ),
        )

    def _write_claim(self, tenant: str, environment: str, idempotency_key: str,
                     key: str, revision: int, digest: str, record_uid: str,
                     *, created_at: str, owns_revision: int = 1) -> None:
        connection = self._store._conn  # noqa: SLF001 - canonical store family
        now = self._now()
        connection.execute(
            "INSERT INTO evidence_checkpoint_claim(tenant, environment, "
            "idempotency_key, checkpoint_key, revision, request_digest, record_uid, "
            "owns_revision, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(tenant, environment, idempotency_key) DO UPDATE SET "
            "revision=excluded.revision, record_uid=excluded.record_uid, "
            "owns_revision=excluded.owns_revision, updated_at=excluded.updated_at",
            (tenant, environment, idempotency_key, key, revision, digest, record_uid,
             owns_revision, created_at, now),
        )


__all__ = [
    "CheckpointError",
    "CheckpointNotFound",
    "CheckpointStore",
    "IdempotencyConflict",
    "PublishResult",
    "RevisionConflict",
    "checkpoint_key",
    "request_digest",
]
