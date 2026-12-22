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

_LAUNCH_SCHEMA = """
CREATE TABLE IF NOT EXISTS evidence_launch (
  tenant TEXT NOT NULL,
  environment TEXT NOT NULL,
  launch_id TEXT NOT NULL,
  mission_id TEXT NOT NULL,
  mission_type TEXT,
  state TEXT NOT NULL,
  initial_mandate TEXT,
  acceptance_criteria_json TEXT NOT NULL,
  sha TEXT,
  historical_budget_seconds REAL,
  budget_remaining_seconds REAL,
  dispatch_state TEXT,
  persistence_error TEXT,
  ack_ref TEXT,
  native_refs_json TEXT NOT NULL,
  review_filiation_json TEXT NOT NULL,
  permissions_json TEXT NOT NULL,
  source TEXT,
  correlation_id TEXT,
  observed_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  last_idempotency_key TEXT,
  request_digest TEXT NOT NULL,
  PRIMARY KEY (tenant, environment, launch_id)
);
CREATE TABLE IF NOT EXISTS evidence_launch_event (
  tenant TEXT NOT NULL,
  environment TEXT NOT NULL,
  launch_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  kind TEXT NOT NULL,
  observed_at TEXT,
  payload_json TEXT NOT NULL,
  request_digest TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (tenant, environment, launch_id, idempotency_key)
);
CREATE TABLE IF NOT EXISTS evidence_launch_idempotency (
  tenant TEXT NOT NULL,
  environment TEXT NOT NULL,
  launch_id TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  request_digest TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (tenant, environment, launch_id, idempotency_key)
);
CREATE INDEX IF NOT EXISTS evidence_launch_lookup
  ON evidence_launch(tenant, environment, mission_id, state, updated_at);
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
        self._ensure_launch_tables()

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



    # -- launch registry (additive v1 extension, #45/#770/#792) ------------
    def _ensure_launch_tables(self) -> None:
        connection = self._store._conn  # noqa: SLF001
        with self._store._lock:  # noqa: SLF001
            connection.executescript(_LAUNCH_SCHEMA)
            connection.commit()

    @staticmethod
    def _launch_digest(request: Any) -> str:
        return _sha256_hex({
            "tenant": request.tenant,
            "environment": request.environment,
            "launch_id": request.launch_id,
            "state": request.state,
            "mission_id": request.mission_id,
            "mission_type": request.mission_type,
            "initial_mandate": request.initial_mandate,
            "acceptance_criteria": request.acceptance_criteria,
            "sha": request.sha,
            "historical_budget_seconds": request.historical_budget_seconds,
            "budget_remaining_seconds": request.budget_remaining_seconds,
            "dispatch_state": request.dispatch_state,
            "persistence_error": request.persistence_error,
            "ack_ref": request.ack_ref,
            "native_refs": request.native_refs,
            "review_filiation": request.review_filiation,
            "permissions": request.permissions,
            "source": request.source,
            "correlation_id": request.correlation_id,
            "observed_at": request.observed_at,
        })

    @staticmethod
    def _launch_event_digest(request: Any) -> str:
        return _sha256_hex({
            "tenant": request.tenant,
            "environment": request.environment,
            "launch_id": request.launch_id,
            "kind": request.kind,
            "observed_at": request.observed_at,
            "payload": request.payload,
        })

    def _launch_row_to_view(self, row: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "launch_id": row["launch_id"],
            "tenant": row["tenant"],
            "environment": row["environment"],
            "mission_id": row["mission_id"],
            "mission_type": row.get("mission_type"),
            "state": row["state"],
            "initial_mandate": row.get("initial_mandate"),
            "acceptance_criteria": json.loads(row.get("acceptance_criteria_json") or "[]"),
            "sha": row.get("sha"),
            "historical_budget_seconds": row.get("historical_budget_seconds"),
            "budget_remaining_seconds": row.get("budget_remaining_seconds"),
            "dispatch_state": row.get("dispatch_state"),
            "persistence_error": row.get("persistence_error"),
            "ack_ref": row.get("ack_ref"),
            "native_refs": json.loads(row.get("native_refs_json") or "[]"),
            "review_filiation": json.loads(row.get("review_filiation_json") or "[]"),
            "permissions": json.loads(row.get("permissions_json") or "{}"),
            "source": row.get("source"),
            "correlation_id": row.get("correlation_id"),
            "observed_at": row.get("observed_at"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _get_launch_row(self, tenant: str, environment: str, launch_id: str) -> dict[str, Any] | None:
        tenant, environment = self._scope(tenant, environment)
        connection = self._store._conn  # noqa: SLF001
        row = connection.execute(
            "SELECT * FROM evidence_launch WHERE tenant=? AND environment=? AND launch_id=?",
            (tenant, environment, launch_id),
        ).fetchone()
        return dict(row) if row is not None else None

    def register_launch(self, request: Any) -> dict[str, Any]:
        """Register a launch durably before dispatch (idempotent)."""
        tenant, environment = self._scope(request.tenant, request.environment)
        try:
            self._ensure_safe_identifier("idempotency_key", request.idempotency_key)
            self._ensure_safe_identifier("launch_id", request.launch_id)
        except self._contract.EvidenceContractError as exc:
            raise CheckpointError(str(exc), code=ERR_INVALID_REQUEST) from None
        digest = self._launch_digest(request)
        now = self._now()
        observed_at = self._contract.normalize_timestamp(request.observed_at or now)
        connection = self._store._conn  # noqa: SLF001
        with self._store._lock:  # noqa: SLF001
            try:
                connection.execute("BEGIN IMMEDIATE")
                existing = self._get_launch_row(tenant, environment, request.launch_id)
                # Preserve the last attested legacy pair before changing the projection.
                if existing is not None and existing.get("last_idempotency_key") and existing.get("request_digest"):
                    connection.execute(
                        """INSERT OR IGNORE INTO evidence_launch_idempotency(tenant, environment, launch_id, idempotency_key, request_digest, created_at) VALUES (?,?,?,?,?,?)""",
                        (tenant, environment, request.launch_id, existing["last_idempotency_key"], existing["request_digest"], now),
                    )
                known = connection.execute(
                    "SELECT request_digest FROM evidence_launch_idempotency WHERE tenant=? AND environment=? AND launch_id=? AND idempotency_key=?",
                    (tenant, environment, request.launch_id, request.idempotency_key),
                ).fetchone()
                if known is not None:
                    if known["request_digest"] != digest:
                        raise IdempotencyConflict("idempotency key was already used with a different launch request")
                    if existing is None:
                        raise CheckpointNotFound(f"no launch with identifier {request.launch_id!r}")
                    connection.commit()
                    view = self._launch_row_to_view(existing)
                    view["replayed"] = True
                    return view

                if existing is not None:
                    old_budget = existing.get("budget_remaining_seconds")
                    new_budget = request.budget_remaining_seconds
                    if (
                        old_budget is not None and new_budget is not None and new_budget > old_budget
                    ) or (
                        existing.get("dispatch_state") == "DISPATCHED"
                        and request.dispatch_state == "NOT_DISPATCHED"
                    ):
                        raise IdempotencyConflict("unattested launch update would regress dispatch or budget")
                    # The initial mission contract is immutable.
                    immutable = {
                        "mission_id": (existing.get("mission_id"), request.mission_id),
                        "initial_mandate": (existing.get("initial_mandate"), request.initial_mandate),
                        "acceptance_criteria": (json.loads(existing.get("acceptance_criteria_json") or "[]"), request.acceptance_criteria),
                        "historical_budget_seconds": (existing.get("historical_budget_seconds"), request.historical_budget_seconds),
                    }
                    changed = [k for k,(old_v,new_v) in immutable.items() if old_v != new_v]
                    if changed:
                        connection.rollback()
                        raise IdempotencyConflict("launch immutable field(s) cannot be rewritten silently: " + ",".join(changed))
                    # F02: monotonic projection.
                    existing_state = str(existing.get("state") or "").upper()
                    existing_dispatch = str(existing.get("dispatch_state") or "").upper()
                    new_state = str(request.state or "").upper() or existing_state
                    new_dispatch = str(request.dispatch_state or "").upper() or existing_dispatch
                    if existing_dispatch == "DISPATCHED" and new_dispatch != "DISPATCHED":
                        new_dispatch = "DISPATCHED"
                    if existing_state == "DISPATCHED" and new_state != "DISPATCHED":
                        new_state = "DISPATCHED"
                    ack_ref = existing.get("ack_ref")
                    if request.ack_ref:
                        ack_row = connection.execute(
                            """SELECT 1 FROM evidence_launch_event
                               WHERE tenant=? AND environment=? AND launch_id=? AND kind='ACK'
                               AND json_extract(payload_json, '$.ack_ref')=? LIMIT 1""",
                            (tenant, environment, request.launch_id, request.ack_ref),
                        ).fetchone()
                        if ack_row is not None:
                            ack_ref = request.ack_ref
                    merged_refs = list(json.loads(existing.get("native_refs_json") or "[]"))
                    for ref in (request.native_refs or []):
                        if ref not in merged_refs:
                            merged_refs.append(ref)
                    merged_filiation = list(json.loads(existing.get("review_filiation_json") or "[]"))
                    for item in (request.review_filiation or []):
                        if item not in merged_filiation:
                            merged_filiation.append(item)
                    budget_remaining = request.budget_remaining_seconds
                    if budget_remaining is None:
                        budget_remaining = existing.get("budget_remaining_seconds")
                    connection.execute("""UPDATE evidence_launch SET mission_type=?, state=?, sha=?, budget_remaining_seconds=?, dispatch_state=?, persistence_error=?, ack_ref=?, native_refs_json=?, review_filiation_json=?, permissions_json=?, source=?, correlation_id=?, observed_at=?, updated_at=?, last_idempotency_key=?, request_digest=? WHERE tenant=? AND environment=? AND launch_id=?""",
                        (request.mission_type, new_state, request.sha, budget_remaining, new_dispatch, request.persistence_error, ack_ref, _canonical_json(merged_refs), _canonical_json(merged_filiation), _canonical_json(request.permissions), request.source, request.correlation_id, observed_at, now, request.idempotency_key, digest, tenant, environment, request.launch_id))
                    connection.execute("""INSERT OR IGNORE INTO evidence_launch_idempotency(tenant, environment, launch_id, idempotency_key, request_digest, created_at) VALUES (?,?,?,?,?,?)""",
                        (tenant, environment, request.launch_id, request.idempotency_key, digest, now))
                    connection.commit()
                    row = self._get_launch_row(tenant, environment, request.launch_id)
                    view = self._launch_row_to_view(row); view["replayed"] = False; view["updated"] = True; return view
                # An ACK event can only be appended after registration.
                ack_ref = None
                connection.execute("""INSERT INTO evidence_launch(tenant, environment, launch_id, mission_id, mission_type, state, initial_mandate, acceptance_criteria_json, sha, historical_budget_seconds, budget_remaining_seconds, dispatch_state, persistence_error, ack_ref, native_refs_json, review_filiation_json, permissions_json, source, correlation_id, observed_at, created_at, updated_at, last_idempotency_key, request_digest) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (tenant, environment, request.launch_id, request.mission_id, request.mission_type, request.state, request.initial_mandate, _canonical_json(request.acceptance_criteria), request.sha, request.historical_budget_seconds, request.budget_remaining_seconds, request.dispatch_state, request.persistence_error, ack_ref, _canonical_json(request.native_refs), _canonical_json(request.review_filiation), _canonical_json(request.permissions), request.source, request.correlation_id, observed_at, now, now, request.idempotency_key, digest))
                connection.execute("""INSERT OR IGNORE INTO evidence_launch_idempotency(tenant, environment, launch_id, idempotency_key, request_digest, created_at) VALUES (?,?,?,?,?,?)""",
                    (tenant, environment, request.launch_id, request.idempotency_key, digest, now))
                connection.commit()
            except Exception:
                try: connection.rollback()
                except sqlite3.Error: pass
                raise
        row = self._get_launch_row(tenant, environment, request.launch_id)
        view = self._launch_row_to_view(row); view["replayed"] = False; view["updated"] = False; return view

    def get_launch(self, tenant: str, environment: str, launch_id: str) -> dict[str, Any]:
        row = self._get_launch_row(tenant, environment, launch_id)
        if row is None: raise CheckpointNotFound(f"no launch with identifier {launch_id!r}")
        return self._launch_row_to_view(row)

    def list_launches(self, tenant: str, environment: str, *, launch_id: str | None = None, mission_id: str | None = None, state: str | None = None, from_ts: str | None = None, to_ts: str | None = None, correlation_id: str | None = None, limit: int = 50) -> dict[str, Any]:
        tenant, environment = self._scope(tenant, environment)
        if limit < 1 or limit > 200: raise CheckpointError("limit must be between 1 and 200", code=ERR_INVALID_REQUEST)
        clauses=["tenant=?","environment=?"]; params=[tenant,environment]
        if launch_id: clauses.append("launch_id=?"); params.append(launch_id)
        if mission_id: clauses.append("mission_id=?"); params.append(mission_id)
        if state: clauses.append("state=?"); params.append(state.upper())
        if correlation_id: clauses.append("correlation_id=?"); params.append(correlation_id)
        if from_ts: clauses.append("COALESCE(observed_at, created_at) >= ?"); params.append(from_ts)
        if to_ts: clauses.append("COALESCE(observed_at, created_at) <= ?"); params.append(to_ts)
        where=" AND ".join(clauses)
        connection = self._store._conn  # noqa: SLF001
        with self._store._lock:  # noqa: SLF001
            rows = connection.execute(f"SELECT * FROM evidence_launch WHERE {where} ORDER BY updated_at DESC, launch_id DESC LIMIT ?", (*params, limit+1)).fetchall()
        items=[self._launch_row_to_view(dict(r)) for r in rows[:limit]]
        truncated=len(rows)>limit
        ambiguous=(not launch_id) and len(items)>1
        return {"items":items,"count":len(items),"ambiguous":ambiguous,"truncated":truncated,"query":{"launch_id":launch_id,"mission_id":mission_id,"state":state,"from":from_ts,"to":to_ts,"correlation_id":correlation_id,"limit":limit}}

    def record_launch_event(self, request: Any) -> dict[str, Any]:
        tenant, environment = self._scope(request.tenant, request.environment)
        try:
            self._ensure_safe_identifier("idempotency_key", request.idempotency_key)
            self._ensure_safe_identifier("launch_id", request.launch_id)
        except self._contract.EvidenceContractError as exc:
            raise CheckpointError(str(exc), code=ERR_INVALID_REQUEST) from None
        digest=self._launch_event_digest(request); now=self._now(); observed_at=self._contract.normalize_timestamp(request.observed_at or now)
        connection=self._store._conn  # noqa: SLF001
        with self._store._lock:  # noqa: SLF001
            try:
                connection.execute("BEGIN IMMEDIATE")
                launch=self._get_launch_row(tenant, environment, request.launch_id)
                if launch is None: connection.rollback(); raise CheckpointNotFound(f"no launch with identifier {request.launch_id!r}")
                existing=connection.execute("SELECT * FROM evidence_launch_event WHERE tenant=? AND environment=? AND launch_id=? AND idempotency_key=?", (tenant,environment,request.launch_id,request.idempotency_key)).fetchone()
                if existing is not None:
                    existing=dict(existing)
                    if existing["request_digest"] != digest: connection.rollback(); raise IdempotencyConflict("idempotency key was already used with a different launch event")
                    connection.rollback(); return {"launch_id":request.launch_id,"event_idempotency_key":request.idempotency_key,"kind":existing["kind"],"replayed":True,"observed_at":existing.get("observed_at"),"created_at":existing.get("created_at")}
                if request.kind == "ACK" and request.payload.get("ack_ref"):
                    duplicate = connection.execute(
                        """SELECT idempotency_key, kind, observed_at, payload_json, created_at
                           FROM evidence_launch_event
                           WHERE tenant=? AND environment=? AND launch_id=? AND kind='ACK'
                           AND json_extract(payload_json, '$.ack_ref')=?
                           ORDER BY created_at, idempotency_key LIMIT 1""",
                        (tenant, environment, request.launch_id, request.payload["ack_ref"]),
                    ).fetchone()
                    if duplicate is not None:
                        if json.loads(duplicate["payload_json"]) != request.payload:
                            raise IdempotencyConflict("ACK reference was already used with different evidence")
                        connection.rollback()
                        return {
                            "launch_id": request.launch_id,
                            "event_idempotency_key": duplicate["idempotency_key"],
                            "kind": duplicate["kind"],
                            "replayed": True,
                            "observed_at": duplicate["observed_at"],
                            "created_at": duplicate["created_at"],
                        }
                connection.execute("""INSERT INTO evidence_launch_event(tenant, environment, launch_id, idempotency_key, kind, observed_at, payload_json, request_digest, created_at) VALUES (?,?,?,?,?,?,?,?,?)""", (tenant,environment,request.launch_id,request.idempotency_key,request.kind,observed_at,_canonical_json(request.payload),digest,now))
                payload=request.payload or {}; updates=[]; params=[]
                if request.kind=="ACK" and payload.get("ack_ref"): updates.append("ack_ref=?"); params.append(str(payload["ack_ref"]))
                if request.kind=="NATIVE_ID" and payload.get("native_id"):
                    refs=json.loads(launch.get("native_refs_json") or "[]"); nid=str(payload["native_id"])
                    if nid not in refs: refs.append(nid); updates.append("native_refs_json=?"); params.append(_canonical_json(refs))
                if request.kind=="REVIEW" and isinstance(payload.get("review"), dict):
                    fil=json.loads(launch.get("review_filiation_json") or "[]"); fil.append(dict(payload["review"])); updates.append("review_filiation_json=?"); params.append(_canonical_json(fil))
                if request.kind=="STATUS" and payload.get("state"): updates.append("state=?"); params.append(str(payload["state"]).upper())
                if payload.get("sha"): updates.append("sha=?"); params.append(str(payload["sha"]).lower())
                if updates:
                    updates.append("updated_at=?"); params.append(now); params.extend([tenant,environment,request.launch_id])
                    connection.execute(f"UPDATE evidence_launch SET {', '.join(updates)} WHERE tenant=? AND environment=? AND launch_id=?", params)
                connection.commit()
            except Exception:
                try: connection.rollback()
                except sqlite3.Error: pass
                raise
        return {"launch_id":request.launch_id,"event_idempotency_key":request.idempotency_key,"kind":request.kind,"replayed":False,"observed_at":observed_at,"created_at":now}

    def list_launch_events(self, tenant: str, environment: str, launch_id: str, *, limit: int = 200) -> list[dict[str, Any]]:
        tenant, environment = self._scope(tenant, environment)
        if self._get_launch_row(tenant, environment, launch_id) is None: raise CheckpointNotFound(f"no launch with identifier {launch_id!r}")
        connection=self._store._conn  # noqa: SLF001
        with self._store._lock:  # noqa: SLF001
            rows=connection.execute("""SELECT * FROM evidence_launch_event WHERE tenant=? AND environment=? AND launch_id=? ORDER BY created_at ASC, idempotency_key ASC LIMIT ?""",(tenant,environment,launch_id,limit)).fetchall()
        out=[]
        for r in rows:
            d=dict(r); d["payload"]=json.loads(d.pop("payload_json") or "{}"); d.pop("request_digest",None); out.append(d)
        return out

    def get_launch_context(self, tenant: str, environment: str, launch_id: str, *, step_id: str | None = None) -> dict[str, Any]:
        launch=self.get_launch(tenant,environment,launch_id)
        events=self.list_launch_events(tenant,environment,launch_id)
        checkpoint=None; checkpoint_error=None; mission_id=launch.get("mission_id"); resolved_step=step_id
        if mission_id:
            try:
                if resolved_step:
                    checkpoint=self.current(tenant,environment,mission_id,resolved_step)
                else:
                    tenant_s,env_s=self._scope(tenant,environment); connection=self._store._conn  # noqa: SLF001
                    with self._store._lock:  # noqa: SLF001
                        rows=connection.execute("""SELECT correlation_json, payload_json, revision, observed_at FROM evidence_record WHERE tenant=? AND environment=? AND source=? AND correlation_json LIKE ? ORDER BY observed_at DESC LIMIT 200""",(tenant_s,env_s,SOURCE,f'%"mission_id":"{mission_id}"%')).fetchall()
                    candidates=[]
                    for r in rows:
                        corr=json.loads(r["correlation_json"] or "{}"); payload=json.loads(r["payload_json"] or "{}")
                        if corr.get("mission_id")==mission_id:
                            candidates.append({"step_id":payload.get("step_id") or corr.get("step_id"),"revision":int(r["revision"] or 0),"observed_at":r["observed_at"]})
                    if candidates:
                        candidates.sort(key=lambda x:(str(x.get("observed_at") or ""), x.get("revision") or 0))
                        resolved_step=candidates[-1].get("step_id")
                        if resolved_step: checkpoint=self.current(tenant,environment,mission_id,resolved_step)
            except Exception as exc:  # noqa: BLE001
                checkpoint_error={"code":getattr(exc,"code","internal"),"message":str(exc)}
        return {"launch":launch,"initial_mandate":launch.get("initial_mandate"),"acceptance_criteria":launch.get("acceptance_criteria") or [],"sha":launch.get("sha"),"historical_budget_seconds":launch.get("historical_budget_seconds"),"budget_remaining_seconds":(checkpoint or {}).get("budget_remaining_seconds",launch.get("budget_remaining_seconds")),"current_checkpoint":checkpoint,"current_checkpoint_step_id":resolved_step,"review_filiation":launch.get("review_filiation") or [],"events":events,"ambiguity":{"ambiguous":False,"candidates":[]},"checkpoint_lookup_error":checkpoint_error}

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
