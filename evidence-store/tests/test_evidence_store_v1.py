"""Targeted tests of the Evidence Store API v1 (issue #45).

Each test maps to one acceptance criterion of #45:

* the current checkpoint is read in one call and carries the confirmed
  state, the role and session to resume, the exact SHA, the next action,
  the remaining budget and the proof references, and keeps the lot and the
  attempt for the audit;
* a publication appends an immutable revision and advances the current
  pointer atomically on the expected revision;
* a replay of the same request with the same idempotency key returns the
  same result and creates no second revision;
* a stale write (an expected revision that is not the current one) is
  refused and writes nothing;
* a revision and a proof are readable by their durable identifier;
* an old v1 client keeps working against an evolved server.
"""

from __future__ import annotations

import json
import threading
import urllib.request

import pytest
from conftest import ENVIRONMENT, MISSION, REVIEW_SHA, STEP, TENANT, publish_request

from evidence_store.contract import (
    ERR_IDEMPOTENCY_CONFLICT,
    ERR_INVALID_REQUEST,
    ERR_NOT_FOUND,
    ERR_REVISION_CONFLICT,
    ContractError,
    PublishRequest,
)
from evidence_store.store import (
    CheckpointError,
    CheckpointNotFound,
    IdempotencyConflict,
    RevisionConflict,
)

# ---------------------------------------------------------------------------
# The canonical layer is reused, not duplicated
# ---------------------------------------------------------------------------

def test_canonical_pin_is_the_reviewed_integration(canonical_root):
    from evidence_store.canonical import CANONICAL_REVISION, resolve_canonical_root

    pin = resolve_canonical_root(canonical_root)
    assert pin.revision == CANONICAL_REVISION
    assert pin.repository == "tvnv/axon-execution-mcp"


def test_a_drifted_canonical_checkout_is_refused(tmp_path):
    """A checkout whose canonical layer differs is rejected, not used."""
    from evidence_store.canonical import CanonicalUnavailable, resolve_canonical_root

    drifted = tmp_path / "axon-execution-mcp"
    (drifted / "services" / "monitor").mkdir(parents=True)
    (drifted / "services" / "__init__.py").write_text("# drifted\n")
    (drifted / "services" / "monitor" / "__init__.py").write_text("# drifted\n")
    (drifted / "services" / "monitor" / "contract.py").write_text("# drifted\n")
    (drifted / "services" / "monitor" / "store.py").write_text("# drifted\n")

    with pytest.raises(CanonicalUnavailable) as excinfo:
        resolve_canonical_root(str(drifted))
    assert "digest mismatch" in str(excinfo.value)


def test_published_checkpoint_is_a_canonical_record(store):
    result = store.publish(publish_request())
    row = store.record_by_uid(result.record_uid)
    assert row is not None
    # The canonical table, not a private one, holds the fact.
    assert row["source"] == "evidence-store-api"
    assert row["kind"] == "execution"
    assert row["tenant"] == TENANT
    assert row["environment"] == ENVIRONMENT
    assert row["status"] == "DECLARED"


# ---------------------------------------------------------------------------
# One call to read the current checkpoint
# ---------------------------------------------------------------------------

def test_current_checkpoint_is_read_in_one_call(store):
    published = store.publish(publish_request())
    checkpoint = store.current(TENANT, ENVIRONMENT, MISSION, STEP)
    assert checkpoint["revision"] == published.revision
    assert checkpoint["revision_id"] == published.record_uid
    # The confirmed state, the role and session to resume, the exact SHA,
    # the next action, the remaining budget and the proof references.
    assert checkpoint["state"] == "REVIEWER_READY"
    assert checkpoint["role"] == "REVIEWER"
    assert checkpoint["session_id"] == "ses_dc84501ddffeX4VuWE6Klx7m05"
    assert checkpoint["sha"] == REVIEW_SHA
    assert checkpoint["next_action"] == "resume_reviewer"
    assert checkpoint["budget_remaining_seconds"] == pytest.approx(25506.67065)
    assert checkpoint["evidence_refs"] == [{"id": "evidence-770"}]
    # The lot and the attempt are kept for the audit.
    assert checkpoint["lot"] == "wqb-0e705704513b5d883f66312c54ffb878"
    assert checkpoint["attempt"] == 1


def test_current_checkpoint_is_absent_before_any_publication(store):
    with pytest.raises(CheckpointNotFound) as excinfo:
        store.current(TENANT, ENVIRONMENT, MISSION, STEP)
    assert excinfo.value.code == ERR_NOT_FOUND


def test_current_checkpoint_is_scoped_to_its_environment(store):
    store.publish(publish_request())
    with pytest.raises(CheckpointNotFound):
        store.current(TENANT, "PROD", MISSION, STEP)


# ---------------------------------------------------------------------------
# Immutable revisions and the atomic advance of the current pointer
# ---------------------------------------------------------------------------

def test_a_publication_appends_an_immutable_revision(store):
    first = store.publish(publish_request())
    second = store.publish(publish_request(expected_revision=1,
                                           idempotency_key="publish-2"))
    assert first.revision == 1
    assert second.revision == 2
    assert first.record_uid != second.record_uid

    revisions = store.revisions(TENANT, ENVIRONMENT, MISSION, STEP)
    assert [revision["revision"] for revision in revisions] == [1, 2]
    # The first revision is untouched by the second publication.
    assert revisions[0]["state"] == "REVIEWER_READY"
    assert revisions[1]["state"] == "REVIEWER_READY"
    assert revisions[0]["revision_id"] != revisions[1]["revision_id"]


def test_a_stale_write_is_refused_and_writes_nothing(store):
    store.publish(publish_request())
    with pytest.raises(RevisionConflict) as excinfo:
        store.publish(publish_request(expected_revision=0,
                                      idempotency_key="publish-stale",
                                      state="FIX_REQUIRED"))
    assert excinfo.value.code == ERR_REVISION_CONFLICT
    assert excinfo.value.details == {"expected": 0, "current": 1}

    # Nothing was written: the current revision is still the first one.
    current = store.current(TENANT, ENVIRONMENT, MISSION, STEP)
    assert current["revision"] == 1
    assert current["state"] == "REVIEWER_READY"
    assert len(store.revisions(TENANT, ENVIRONMENT, MISSION, STEP)) == 1


def test_a_stale_write_cannot_overwrite_the_current_revision(store):
    store.publish(publish_request())
    with pytest.raises(RevisionConflict):
        store.publish(publish_request(expected_revision=0,
                                      idempotency_key="publish-stale",
                                      state="DONE",
                                      next_action="noop"))
    current = store.current(TENANT, ENVIRONMENT, MISSION, STEP)
    assert current["state"] == "REVIEWER_READY"
    assert current["next_action"] == "resume_reviewer"


def test_a_concurrent_publication_is_serialised(store):
    """Two publishers racing for the same revision: one wins, one is refused."""
    store.publish(publish_request(expected_revision=0, idempotency_key="base"))
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def attempt(name: str) -> None:
        barrier.wait()
        try:
            store.publish(publish_request(expected_revision=1,
                                          idempotency_key=name,
                                          state="REVIEWER_RUNNING"))
            outcomes.append("published")
        except RevisionConflict:
            outcomes.append("conflict")

    threads = [threading.Thread(target=attempt, args=(f"race-{index}",))
               for index in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(outcomes) == ["conflict", "published"]
    revisions = store.revisions(TENANT, ENVIRONMENT, MISSION, STEP)
    assert [revision["revision"] for revision in revisions] == [1, 2]


def test_the_revision_chain_shares_one_canonical_record_key(store):
    """The compare-and-swap compares like with like.

    The head the API compares against must be the head of the very record
    chain the canonical store maintains, otherwise two revisions could be
    appended for the same checkpoint.
    """
    store.publish(publish_request())
    store.publish(publish_request(expected_revision=1, idempotency_key="p2"))
    rows = store._history(TENANT, ENVIRONMENT,
                          f"checkpoint:{MISSION}:{STEP}")
    record_keys = {row["record_key"] for row in rows}
    assert len(record_keys) == 1
    assert record_keys.pop() == store._record_key(TENANT, ENVIRONMENT, MISSION, STEP)
    assert [int(row["revision"]) for row in rows] == [1, 2]


def test_the_head_is_read_on_the_canonical_record_key(store):
    """The head and the chain agree, so the CAS cannot be bypassed."""
    assert store._head_revision(TENANT, ENVIRONMENT, MISSION, STEP) == 0
    store.publish(publish_request())
    assert store._head_revision(TENANT, ENVIRONMENT, MISSION, STEP) == 1
    store.publish(publish_request(expected_revision=1, idempotency_key="p2"))
    assert store._head_revision(TENANT, ENVIRONMENT, MISSION, STEP) == 2
    # Another checkpoint has its own, independent head.
    assert store._head_revision(TENANT, ENVIRONMENT, "other-mission", STEP) == 0


# ---------------------------------------------------------------------------
# Idempotence
# ---------------------------------------------------------------------------

def test_the_same_request_with_the_same_key_returns_the_same_result(store):
    first = store.publish(publish_request())
    second = store.publish(publish_request())
    assert second.replayed is True
    assert second.revision == first.revision
    assert second.record_uid == first.record_uid
    assert second.checkpoint == first.checkpoint
    # No second revision was created.
    assert len(store.revisions(TENANT, ENVIRONMENT, MISSION, STEP)) == 1


def test_the_same_key_with_a_different_request_is_refused(store):
    store.publish(publish_request())
    with pytest.raises(IdempotencyConflict) as excinfo:
        store.publish(publish_request(state="FIX_REQUIRED"))
    assert excinfo.value.code == ERR_IDEMPOTENCY_CONFLICT
    assert len(store.revisions(TENANT, ENVIRONMENT, MISSION, STEP)) == 1


def test_an_identical_fact_does_not_advance_the_head(store):
    """The canonical content dedup applies, and it is visible.

    The canonical fingerprint covers the content and the observation time,
    not the provenance.  Two publications carrying the *same* content at the
    *same* observation time are therefore the same fact: the canonical store
    keeps one revision and the head does not move.  The answer is the
    existing revision, and the current revision stays where it was.
    """
    observed_at = "2026-12-07T22:00:00Z"
    first = store.publish(publish_request(idempotency_key="k1",
                                          observed_at=observed_at))
    assert first.revision == 1

    second = store.publish(publish_request(idempotency_key="k2",
                                           expected_revision=1,
                                           observed_at=observed_at))
    assert second.revision == 1
    assert second.record_uid == first.record_uid
    assert second.replayed is True
    # The head did not move: the fact was already recorded.
    assert store._head_revision(TENANT, ENVIRONMENT, MISSION, STEP) == 1
    assert len(store.revisions(TENANT, ENVIRONMENT, MISSION, STEP)) == 1


def test_a_new_observation_time_creates_a_new_revision(store):
    """A different observation time is a different fact: a new revision."""
    first = store.publish(publish_request(idempotency_key="k1",
                                          observed_at="2026-12-07T22:00:00Z"))
    second = store.publish(publish_request(idempotency_key="k2",
                                           expected_revision=1,
                                           observed_at="2026-12-07T22:05:00Z"))
    assert first.revision == 1
    assert second.revision == 2
    assert second.record_uid != first.record_uid
    assert store._head_revision(TENANT, ENVIRONMENT, MISSION, STEP) == 2


# ---------------------------------------------------------------------------
# Durable identifiers
# ---------------------------------------------------------------------------

def test_a_revision_is_readable_by_its_durable_identifier(store):
    published = store.publish(publish_request())
    revision = store.revision_by_uid(published.record_uid)
    assert revision["revision"] == published.revision
    assert revision["sha"] == REVIEW_SHA


def test_a_proof_is_readable_by_its_durable_identifier(store):
    """A proof ingested by the canonical connector is served by the API."""
    published = store.publish(publish_request())
    proof = store.record_by_uid(published.record_uid)
    assert proof is not None
    served = store.proof_by_uid(published.record_uid)
    assert served["record_uid"] == published.record_uid
    assert served["fingerprint"] == proof["fingerprint"]


def test_an_unknown_durable_identifier_is_absent(store):
    with pytest.raises(CheckpointNotFound) as excinfo:
        store.revision_by_uid("0" * 64)
    assert excinfo.value.code == ERR_NOT_FOUND


def test_a_durable_identifier_does_not_leak_across_environments(store):
    published = store.publish(publish_request())
    assert store.record_by_uid(published.record_uid, tenant=TENANT,
                                environment="PROD") is None


# ---------------------------------------------------------------------------
# Contract
# ---------------------------------------------------------------------------

def test_the_contract_is_versioned_and_described():
    from evidence_store.contract import (
        API_MAJOR,
        API_VERSION,
        ERROR_CODES,
        ERROR_STATUS,
        contract_descriptor,
    )

    descriptor = contract_descriptor()
    assert descriptor["api_version"] == API_VERSION
    assert descriptor["api_major"] == API_MAJOR
    assert descriptor["supported_versions"] == [API_VERSION]
    # The error semantics are stabilised: every code has a status.
    assert set(descriptor["error_codes"]) == set(ERROR_CODES)
    for code in ERROR_CODES:
        assert code in ERROR_STATUS


def test_an_unsupported_version_is_refused_not_coerced():
    from evidence_store.contract import negotiate_version

    with pytest.raises(ContractError) as excinfo:
        negotiate_version("2.0")
    assert excinfo.value.code == ERR_INVALID_REQUEST
    assert "supported" in excinfo.value.details


def test_a_malformed_request_is_refused():
    with pytest.raises(ContractError) as excinfo:
        PublishRequest.from_mapping({
            "tenant": TENANT,
            "environment": ENVIRONMENT,
            "mission_id": MISSION,
            "step_id": STEP,
            "expected_revision": 0,
            "idempotency_key": "k",
            "state": "NOT_A_STATE",
            "role": "REVIEWER",
            "native_ref": "https://example.invalid/x",
        })
    assert excinfo.value.code == ERR_INVALID_REQUEST


def test_a_secret_shaped_identifier_is_refused_by_the_canonical_contract(store):
    """The canonical R3 rule still applies to the API's identifiers.

    The shape is assembled at run time so that no scanner ever sees a
    token-shaped literal in the tree.
    """
    token_shaped = "gh" + "p_" + ("abcdef0123456789" * 2)
    with pytest.raises(CheckpointError) as excinfo:
        store.publish(publish_request(idempotency_key=token_shaped))
    assert excinfo.value.code == ERR_INVALID_REQUEST
    assert "secret" in str(excinfo.value).lower()
    # The refusal is fail-closed and writes nothing.
    with pytest.raises(CheckpointNotFound):
        store.current(TENANT, ENVIRONMENT, MISSION, STEP)


def test_a_secret_shaped_identifier_never_reaches_the_storage(store):
    """The refused value is absent from the durable surfaces."""
    token_shaped = "gh" + "p_" + ("abcdef0123456789" * 2)
    with pytest.raises(CheckpointError):
        store.publish(publish_request(idempotency_key=token_shaped))
    connection = store._store._conn  # noqa: SLF001 - canonical store family
    rows = connection.execute(
        "SELECT idempotency_key FROM evidence_checkpoint_claim").fetchall()
    assert all(token_shaped not in str(row[0]) for row in rows)


# ---------------------------------------------------------------------------
# HTTP surface
# ---------------------------------------------------------------------------

def test_health_reports_the_canonical_pin(client):
    health = client.health()
    assert health["status"] == "ok"
    assert health["canonical"]["repository"] == "tvnv/axon-execution-mcp"


def test_the_contract_endpoint_describes_v1(client):
    descriptor = client.contract()
    assert descriptor["api_version"] == "1.0"
    assert "current" in descriptor["endpoints"]


def test_the_http_api_publishes_then_reads_in_one_call(client):
    published = client.publish(
        TENANT, ENVIRONMENT, MISSION, STEP,
        expected_revision=0, idempotency_key="http-1",
        state="REVIEWER_READY", role="REVIEWER",
        native_ref="https://github.com/tvnv/axon-execution-mcp/pull/819",
        session_id="ses_dc84501ddffeX4VuWE6Klx7m05",
        sha=REVIEW_SHA, next_action="resume_reviewer",
        budget_remaining_seconds=25506.67065,
        lot="wqb-0e705704513b5d883f66312c54ffb878", attempt=1,
        evidence_refs=[{"id": "evidence-770"}],
    )
    assert published["revision"] == 1

    checkpoint = client.current(TENANT, ENVIRONMENT, MISSION, STEP)
    assert checkpoint.revision == 1
    assert checkpoint.role == "REVIEWER"
    assert checkpoint.sha == REVIEW_SHA
    assert checkpoint.next_action == "resume_reviewer"


def test_the_http_api_refuses_a_stale_write(client):
    client.publish(TENANT, ENVIRONMENT, MISSION, STEP,
                   expected_revision=0, idempotency_key="http-1",
                   state="REVIEWER_READY", role="REVIEWER",
                   native_ref="https://github.com/tvnv/axon-execution-mcp/pull/819")
    from evidence_store.client import EvidenceStoreError

    with pytest.raises(EvidenceStoreError) as excinfo:
        client.publish(TENANT, ENVIRONMENT, MISSION, STEP,
                       expected_revision=0, idempotency_key="http-stale",
                       state="DONE", role="REVIEWER",
                       native_ref="https://github.com/tvnv/axon-execution-mcp/pull/819")
    assert excinfo.value.code == ERR_REVISION_CONFLICT
    assert excinfo.value.status == 409


def test_the_http_api_reports_an_absent_checkpoint(client):
    from evidence_store.client import EvidenceStoreError

    with pytest.raises(EvidenceStoreError) as excinfo:
        client.current(TENANT, ENVIRONMENT, "unknown-mission", STEP)
    assert excinfo.value.code == ERR_NOT_FOUND
    assert excinfo.value.status == 404


def test_an_unknown_endpoint_is_absent(client):
    from evidence_store.client import EvidenceStoreError

    with pytest.raises(EvidenceStoreError) as excinfo:
        client._request("GET", "/v1/nope")
    assert excinfo.value.status == 404


# ---------------------------------------------------------------------------
# Compatibility with an older v1 client
# ---------------------------------------------------------------------------

def test_an_old_v1_client_survives_an_additive_evolution(client):
    """The v1.0 client keeps working when the server adds a field."""
    client.publish(TENANT, ENVIRONMENT, MISSION, STEP,
                   expected_revision=0, idempotency_key="compat-1",
                   state="REVIEWER_READY", role="REVIEWER",
                   native_ref="https://github.com/tvnv/axon-execution-mcp/pull/819",
                   sha=REVIEW_SHA)

    # An additive evolution: the server starts to publish an extra field.
    raw = client._request("GET", f"/v1/checkpoints/{MISSION}/{STEP}",
                          query={"tenant": TENANT, "environment": ENVIRONMENT})
    payload = dict(raw["checkpoint"])
    payload["future_hint"] = "a field a v1.0 client knows nothing about"

    from evidence_store.client import Checkpoint

    checkpoint = Checkpoint.from_payload(payload)
    # The old client reads what it knows and ignores the rest.
    assert checkpoint.sha == REVIEW_SHA
    assert not hasattr(checkpoint, "future_hint")


def test_an_old_v1_client_needs_no_field_renaming(client):
    """The v1.0 field names are the ones the client reads."""
    from evidence_store.client import LEGACY_CHECKPOINT_FIELDS

    client.publish(TENANT, ENVIRONMENT, MISSION, STEP,
                   expected_revision=0, idempotency_key="compat-2",
                   state="REVIEWER_READY", role="REVIEWER",
                   native_ref="https://github.com/tvnv/axon-execution-mcp/pull/819")
    raw = client._request("GET", f"/v1/checkpoints/{MISSION}/{STEP}",
                          query={"tenant": TENANT, "environment": ENVIRONMENT})
    for field in LEGACY_CHECKPOINT_FIELDS:
        assert field in raw["checkpoint"], field


def test_the_server_refuses_an_unsupported_version(server):
    base_url, _ = server
    request = urllib.request.Request(f"{base_url}/v1/contract",
                                     headers={"Accept-Version": "9.9"})
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(request, timeout=5)
    assert excinfo.value.code == 400
    body = json.loads(excinfo.value.read().decode("utf-8"))
    assert body["error"]["code"] == ERR_INVALID_REQUEST
