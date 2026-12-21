"""Regression tests of the independent review of PR #46.

Each test here corresponds to a defect the review found and proved.  They
are the guard: a future change that re-introduces one of them fails here.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from conftest import ENVIRONMENT, MISSION, STEP, TENANT, publish_request

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"

#: A token-shaped value, assembled at run time so that no scanner ever sees
#: a token-shaped literal in the tree.
TOKEN_SHAPED = "gh" + "p_" + ("abcdef0123456789" * 2)


# ---------------------------------------------------------------------------
# D1 — the R3 rule must cover every structural identifier the API persists
# ---------------------------------------------------------------------------

def test_a_secret_shaped_tenant_is_refused(store):
    """`tenant` is a structural identifier: it must not carry a secret."""
    from evidence_store.store import CheckpointError

    with pytest.raises(CheckpointError) as excinfo:
        store.publish(publish_request(tenant=TOKEN_SHAPED))
    assert excinfo.value.code == "invalid_request"
    assert "secret" in str(excinfo.value).lower()


def test_a_secret_shaped_tenant_never_reaches_the_storage(store):
    """The refused tenant is absent from every durable surface."""
    from evidence_store.store import CheckpointError

    with pytest.raises(CheckpointError):
        store.publish(publish_request(tenant=TOKEN_SHAPED))
    connection = store._store._conn  # noqa: SLF001 - canonical store family
    for table in ("evidence_record", "evidence_checkpoint_claim"):
        rows = connection.execute(f"SELECT * FROM {table}").fetchall()
        assert all(TOKEN_SHAPED not in str(tuple(row)) for row in rows)


def test_a_secret_shaped_environment_is_refused(store):
    from evidence_store.store import CheckpointError

    with pytest.raises(CheckpointError) as excinfo:
        store.publish(publish_request(environment="ghp_" + "abcdef0123456789"))
    assert excinfo.value.code == "invalid_request"


def test_a_normal_tenant_is_still_accepted(store):
    """The R3 rule must not break the legitimate scope."""
    result = store.publish(publish_request())
    assert result.revision == 1
    assert store.current(TENANT, ENVIRONMENT, MISSION, STEP)["revision"] == 1


# ---------------------------------------------------------------------------
# D2 / D3 / D4 — the HTTP status must come from the contract table
# ---------------------------------------------------------------------------

def _publish_over_http(base: str, body: dict, *, tenant: str = TENANT) -> tuple:
    request = urllib.request.Request(
        f"{base}/v1/checkpoints/{MISSION}/{STEP}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def _get_over_http(base: str, path: str) -> tuple:
    try:
        with urllib.request.urlopen(f"{base}{path}", timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_an_invalid_scope_is_a_client_fault_not_a_server_fault(client):
    """D2 — a malformed scope must be 400, not 500."""
    base = client.base_url
    status, body = _get_over_http(
        base, f"/v1/checkpoints/{MISSION}/{STEP}?tenant=tvnv@host&environment=DEV")
    assert status == 400
    assert body["error"]["code"] == "invalid_request"


def test_an_unknown_environment_is_a_client_fault_not_a_server_fault(client):
    base = client.base_url
    status, body = _get_over_http(
        base, f"/v1/checkpoints/{MISSION}/{STEP}?tenant=tvnv/axon&environment=PRODUCTION")
    assert status == 400
    assert body["error"]["code"] == "invalid_request"


def test_the_status_follows_the_contract_table(client):
    """D3 — the status of a code is the one the contract declares."""
    from evidence_store.contract import ERROR_STATUS

    base = client.base_url
    status, body = _publish_over_http(base, {
        "expected_revision": 0,
        "idempotency_key": TOKEN_SHAPED,
        "state": "REVIEWER_READY",
        "role": "REVIEWER",
        "native_ref": "https://github.com/tvnv/axon-execution-mcp/pull/819",
    })
    assert body["error"]["code"] == "invalid_request"
    assert status == ERROR_STATUS["invalid_request"]
    assert status == 400


def test_every_contract_code_has_a_reachable_producer():
    """D4 — `unavailable` must have a producer, not only a declaration."""
    from evidence_store.contract import ERROR_CODES, ERROR_STATUS

    # The service maps a locked store onto `unavailable`; the mapping is
    # asserted by the locked-database test below.
    assert "unavailable" in ERROR_CODES
    assert ERROR_STATUS["unavailable"] == 503


def test_a_locked_store_is_unavailable_not_internal(canonical_root, tmp_path):
    """D4 — a store held by another process answers 503, not 500."""
    database = tmp_path / "locked.sqlite"
    script = f"""
import json, sys, threading, time, sqlite3, urllib.request, urllib.error
sys.path.insert(0, {str(SRC)!r})
from evidence_store.service import serve
from evidence_store.store import CheckpointStore
store = CheckpointStore({str(database)!r})
srv = serve(store, host='127.0.0.1', port=0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
host, port = srv.server_address[:2]
blocker = sqlite3.connect({str(database)!r}, timeout=1)
blocker.execute("BEGIN EXCLUSIVE")
blocker.execute("CREATE TABLE IF NOT EXISTS _probe(x)")
body = json.dumps({{
    "expected_revision": 0, "idempotency_key": "k",
    "state": "REVIEWER_READY", "role": "REVIEWER",
    "native_ref": "https://github.com/tvnv/axon-execution-mcp/pull/819",
}}).encode()
req = urllib.request.Request(
    "http://%s:%d/v1/checkpoints/m/s?tenant=tvnv/axon&environment=DEV" % (host, port),
    data=body, headers={{"Content-Type": "application/json"}}, method="POST")
try:
    with urllib.request.urlopen(req, timeout=20) as r:
        print(json.dumps({{"status": r.status}}))
except urllib.error.HTTPError as e:
    print(json.dumps({{"status": e.code, "body": json.loads(e.read())}}))
blocker.rollback(); blocker.close()
srv.shutdown(); srv.server_close(); store.close()
"""
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True,
        env={"PATH": "/usr/bin:/bin", "AXON_CANONICAL_ROOT": canonical_root},
        timeout=60,
    )
    answer = json.loads(result.stdout.strip().splitlines()[-1])
    assert answer["status"] == 503, answer
    assert answer["body"]["error"]["code"] == "unavailable", answer


# ---------------------------------------------------------------------------
# D5 — the canonical pin must hold at runtime, not only by convention
# ---------------------------------------------------------------------------

def test_a_drifted_canonical_checkout_is_refused_at_runtime(canonical_root,
                                                            tmp_path):
    """D5 — a canonical layer imported from elsewhere must be refused.

    Python resolves a submodule through the parent package it has already
    imported: a `services` package imported from another checkout wins over
    the pinned root.  The API must refuse that, not advertise a pin it does
    not honour.
    """
    shadow = tmp_path / "shadow"
    shutil.copytree(Path(canonical_root), shadow)
    store_file = shadow / "services" / "monitor" / "store.py"
    store_file.write_text(store_file.read_text(encoding="utf-8") + "\n# drifted\n")

    script = f"""
import json, sys
sys.path.insert(0, {str(shadow)!r})
import services
sys.path.insert(0, {str(SRC)!r})
from evidence_store.canonical import load_canonical
try:
    load_canonical({str(canonical_root)!r})
    print(json.dumps({{"refused": False}}))
except Exception as exc:
    print(json.dumps({{"refused": True, "error": type(exc).__name__,
                       "message": str(exc)[:300]}}))
"""
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True,
        env={"PATH": "/usr/bin:/bin", "AXON_CANONICAL_ROOT": canonical_root},
    )
    answer = json.loads(result.stdout.strip().splitlines()[-1])
    assert answer["refused"] is True, answer
    assert "pinned" in answer["message"], answer


def test_the_pinned_canonical_layer_is_used(canonical_root):
    """The modules actually loaded must be the pinned ones."""
    from evidence_store.canonical import load_canonical

    pin = load_canonical(canonical_root)
    for name in ("services.monitor.store", "services.monitor.contract"):
        module = sys.modules[name]
        assert Path(module.__file__).resolve().is_relative_to(pin.root)


# ---------------------------------------------------------------------------
# D6 — the suite must fail, not skip, when the pin is absent
# ---------------------------------------------------------------------------

def test_the_suite_fails_when_the_canonical_layer_is_not_pinned(tmp_path):
    """D6 — a skipped suite exits 0 and hides a drifting pin."""
    suite = REPO_ROOT / "tests"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(suite), "-q", "--no-header", "-x"],
        capture_output=True, text=True, cwd=REPO_ROOT,
        env={"PATH": "/usr/bin:/bin",
             "AXON_CANONICAL_ROOT": str(tmp_path / "absent"),
             "PYTHONPATH": str(SRC)},
    )
    assert result.returncode != 0, (
        "the suite must fail when the canonical layer is not pinned"
    )
    assert "skipped" not in result.stdout.splitlines()[-1].lower()


# ---------------------------------------------------------------------------
# D9 — the publication must appear in the canonical audit ledger
# ---------------------------------------------------------------------------

def test_a_publication_appears_in_the_canonical_ingest_ledger(store):
    """D9 — the canonical audit trail must record the API's publications."""
    store.publish(publish_request())
    connection = store._store._conn  # noqa: SLF001 - canonical store family
    rows = connection.execute(
        "SELECT tenant, environment, sources_json, inserted_count, status "
        "FROM ingest_run").fetchall()
    assert len(rows) == 1
    assert rows[0][0] == TENANT
    assert rows[0][1] == ENVIRONMENT
    assert "evidence-store-api" in rows[0][2]
    assert rows[0][3] == 1
    assert rows[0][4] == "OK"


def test_a_refused_publication_leaves_no_ledger_entry(store):
    from evidence_store.store import RevisionConflict

    store.publish(publish_request())
    with pytest.raises(RevisionConflict):
        store.publish(publish_request(expected_revision=0,
                                      idempotency_key="stale",
                                      state="DONE"))
    connection = store._store._conn  # noqa: SLF001 - canonical store family
    count = connection.execute("SELECT COUNT(*) FROM ingest_run").fetchone()[0]
    assert count == 1


def test_an_older_claim_table_is_migrated(canonical_root, tmp_path):
    """The claim table changed shape: an existing table must still work.

    ``CREATE TABLE IF NOT EXISTS`` keeps a stale table as it is, so the
    migration has to be explicit.
    """
    database = tmp_path / "legacy.sqlite"
    connection = sqlite3.connect(database)
    connection.executescript(
        "CREATE TABLE IF NOT EXISTS evidence_checkpoint_claim ("
        "tenant TEXT NOT NULL, environment TEXT NOT NULL, "
        "idempotency_key TEXT NOT NULL, checkpoint_key TEXT NOT NULL, "
        "revision INTEGER NOT NULL, request_digest TEXT NOT NULL, "
        "record_uid TEXT, state TEXT NOT NULL, created_at TEXT NOT NULL, "
        "updated_at TEXT NOT NULL, "
        "PRIMARY KEY (tenant, environment, idempotency_key));"
    )
    connection.commit()
    connection.close()

    from evidence_store.store import CheckpointStore

    store = CheckpointStore(str(database), canonical_root=canonical_root)
    try:
        first = store.publish(publish_request())
        assert first.revision == 1
        second = store.publish(publish_request(expected_revision=1,
                                               idempotency_key="k2",
                                               state="REVIEW_DONE"))
        assert second.revision == 2
        columns = {
            row[1] for row in
            store._store._conn.execute(  # noqa: SLF001 - canonical store family
                "PRAGMA table_info(evidence_checkpoint_claim)").fetchall()
        }
        assert "owns_revision" in columns
        assert "state" not in columns
    finally:
        store.close()


def test_a_legacy_claim_table_with_a_deduplicated_revision_is_migrated(
        canonical_root, tmp_path):
    """A legacy table can hold TWO claims on the SAME revision.

    The canonical deduplication maps a second idempotency key onto the
    revision that already exists: the legacy writer recorded that claim with
    a ``record_uid`` too.  Marking every such claim as the owner of its
    revision would give one revision two owners, and the partial UNIQUE
    index would then refuse the table — the service would not start on a
    legacy database that ever recorded a duplicate.
    """
    database = tmp_path / "legacy-dedup.sqlite"
    observed_at = "2026-12-07T22:00:00Z"

    from evidence_store.store import CheckpointStore

    # Real data first: k1 creates revision 1, k2 is the canonical duplicate
    # of the very same fact and maps onto it.
    builder = CheckpointStore(str(database), canonical_root=canonical_root)
    try:
        first = builder.publish(publish_request(idempotency_key="k1",
                                                observed_at=observed_at))
        second = builder.publish(publish_request(idempotency_key="k2",
                                                 expected_revision=1,
                                                 observed_at=observed_at))
        assert first.revision == 1
        assert second.revision == 1
        assert second.record_uid == first.record_uid
        # Downgrade the claim table to the legacy shape the migration must
        # recognise: no owner column, a lifecycle `state` instead.
        connection = builder._store._conn  # noqa: SLF001 - canonical store family
        connection.execute("DROP INDEX evidence_checkpoint_claim_owner")
        connection.execute(
            "ALTER TABLE evidence_checkpoint_claim DROP COLUMN owns_revision")
        connection.execute(
            "ALTER TABLE evidence_checkpoint_claim ADD COLUMN state TEXT "
            "NOT NULL DEFAULT 'published'")
        connection.commit()
    finally:
        builder.close()

    store = CheckpointStore(str(database), canonical_root=canonical_root)
    try:
        # The table migrated and the service opened: the index exists.
        connection = store._store._conn  # noqa: SLF001 - canonical store family
        owners = connection.execute(
            "SELECT tenant, environment, checkpoint_key, revision, "
            "SUM(owns_revision) AS owners "
            "FROM evidence_checkpoint_claim "
            "GROUP BY tenant, environment, checkpoint_key, revision",
        ).fetchall()
        assert owners, "the legacy claims were migrated"
        assert all(int(row["owners"]) == 1 for row in owners), \
            [tuple(row) for row in owners]

        # Both keys still replay onto revision 1, and the store keeps its
        # protocol: a new fact is a new revision with a single owner.
        replay_k1 = store.publish(publish_request(idempotency_key="k1",
                                                  observed_at=observed_at))
        replay_k2 = store.publish(publish_request(idempotency_key="k2",
                                                  expected_revision=1,
                                                  observed_at=observed_at))
        assert replay_k1.revision == 1
        assert replay_k2.revision == 1
        third = store.publish(publish_request(
            idempotency_key="k3", expected_revision=1,
            observed_at="2026-12-07T22:05:00Z"))
        assert third.revision == 2
        owners = connection.execute(
            "SELECT tenant, environment, checkpoint_key, revision, "
            "SUM(owns_revision) AS owners "
            "FROM evidence_checkpoint_claim "
            "GROUP BY tenant, environment, checkpoint_key, revision",
        ).fetchall()
        assert all(int(row["owners"]) == 1 for row in owners), \
            [tuple(row) for row in owners]
    finally:
        store.close()


# ---------------------------------------------------------------------------
# D10 / D11 / D12 — operational robustness
# ---------------------------------------------------------------------------

def test_the_installer_does_not_delete_the_running_venv():
    """D10 — the installer must not remove the venv of the live service."""
    installer = (REPO_ROOT / "deploy" / "install-evidence-store-nuc.sh").read_text(
        encoding="utf-8")
    assert "--exclude '.venv'" in installer


def test_the_service_unit_honours_the_configured_address():
    """D11 — the environment variables must actually be read."""
    main = (REPO_ROOT / "src" / "evidence_store" / "__main__.py").read_text(
        encoding="utf-8")
    assert "AXON_EVIDENCE_STORE_HOST" in main
    assert "AXON_EVIDENCE_STORE_PORT" in main
    assert "AXON_CANONICAL_ROOT" in main


def test_the_service_survives_a_transient_locked_database(canonical_root,
                                                          tmp_path):
    """D12 — a locked database must not kill the process at start-up."""
    database = tmp_path / "startup.sqlite"
    blocker = sqlite3.connect(database, timeout=1)
    blocker.execute("BEGIN EXCLUSIVE")
    blocker.execute("CREATE TABLE IF NOT EXISTS _probe(x)")
    try:
        script = f"""
import sys
sys.path.insert(0, {str(SRC)!r})
from evidence_store.store import CheckpointStore
try:
    store = CheckpointStore({str(database)!r}, open_retries=2, open_retry_delay=0.1)
    print("OPENED")
    store.close()
except Exception as exc:
    print("REFUSED:" + type(exc).__name__)
"""
        result = subprocess.run(
            [sys.executable, "-c", script], capture_output=True, text=True,
            env={"PATH": "/usr/bin:/bin", "AXON_CANONICAL_ROOT": canonical_root},
            timeout=60,
        )
        assert "REFUSED" in result.stdout, result.stdout
        # The failure must be a clean refusal, not a traceback.
        assert "Traceback" not in result.stderr, result.stderr
    finally:
        blocker.rollback()
        blocker.close()


def test_replay_rejects_a_claim_pointing_to_another_mission(store):
    from evidence_store.store import CheckpointError

    original = store.publish(publish_request())
    other = store.publish(publish_request(mission_id="other", idempotency_key="other"))
    with store._store._conn as connection:
        connection.execute(
            "UPDATE evidence_checkpoint_claim SET record_uid=? WHERE idempotency_key=?",
            (other.record_uid, "publish-1"),
        )

    with pytest.raises(CheckpointError) as error:
        store.publish(publish_request())

    assert error.value.code == "internal"
    assert store.current(TENANT, ENVIRONMENT, MISSION, STEP) == original.checkpoint
    independent = publish_request(mission_id="independent", idempotency_key="independent")
    assert store.publish(independent).revision == 1
