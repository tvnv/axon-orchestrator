"""Cross-process behaviour of the checkpoint protocol (issue #45).

The compare-and-swap and the idempotency mapping must hold when the
publishers are *different processes* — the NUC service and a CLI are two
processes sharing the same canonical store.  A thread-level test cannot
prove that: the store lock serialises threads inside one process, so the
race would be invisible.

These tests therefore spawn real processes against a shared database file.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from conftest import ENVIRONMENT, MISSION, REVIEW_SHA, STEP, TENANT

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"

_PUBLISH = """
import json, sys
sys.path.insert(0, {src!r});
from evidence_store.store import CheckpointStore
from evidence_store.contract import PublishRequest
store = CheckpointStore({database!r})
request = PublishRequest.from_mapping({{
    'tenant': {tenant!r}, 'environment': {environment!r},
    'mission_id': {mission!r}, 'step_id': {step!r},
    'expected_revision': {expected!r},
    'idempotency_key': {key!r},
    'state': {state!r}, 'role': 'REVIEWER',
    'native_ref': 'https://github.com/tvnv/axon-execution-mcp/pull/819',
    'sha': {sha!r},
}})
try:
    result = store.publish(request)
    print(json.dumps({{'outcome': 'published', 'revision': result.revision,
                       'record_uid': result.record_uid,
                       'replayed': result.replayed}}))
except Exception as exc:
    print(json.dumps({{'outcome': 'refused', 'error': type(exc).__name__,
                       'code': getattr(exc, 'code', None),
                       'details': getattr(exc, 'details', None)}}))
store.close()
"""


def _publish(database: Path, canonical_root: str, *, expected: int, key: str,
             state: str) -> dict:
    script = _PUBLISH.format(src=str(SRC), database=str(database), tenant=TENANT,
                              environment=ENVIRONMENT, mission=MISSION, step=STEP,
                              expected=expected, key=key, state=state, sha=REVIEW_SHA)
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True,
        env={"PATH": "/usr/bin:/bin", "AXON_CANONICAL_ROOT": canonical_root},
    )
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_two_processes_cannot_publish_the_same_revision(canonical_root, tmp_path):
    """The compare-and-swap holds across processes: one wins, one is refused."""
    database = tmp_path / "evidence.sqlite"
    first = _publish(database, canonical_root, expected=0, key="cross-1",
                     state="REVIEWER_READY")
    assert first["outcome"] == "published"
    assert first["revision"] == 1

    # A second process with the stale expected revision is refused.
    stale = _publish(database, canonical_root, expected=0, key="cross-2",
                     state="FIX_REQUIRED")
    assert stale["outcome"] == "refused"
    assert stale["code"] == "revision_conflict"
    assert stale["details"] == {"expected": 0, "current": 1}


def test_two_processes_sharing_an_idempotency_key_replay(canonical_root,
                                                           tmp_path):
    """The idempotent replay holds across processes too.

    The second process must get the very same result — not a conflict — and
    must not create a second revision.
    """
    database = tmp_path / "evidence.sqlite"
    first = _publish(database, canonical_root, expected=0, key="same-key",
                     state="REVIEWER_READY")
    assert first["outcome"] == "published"
    assert first["revision"] == 1

    replay = _publish(database, canonical_root, expected=0, key="same-key",
                      state="REVIEWER_READY")
    assert replay["outcome"] == "published"
    assert replay["replayed"] is True
    assert replay["revision"] == first["revision"]
    assert replay["record_uid"] == first["record_uid"]


def test_two_processes_reusing_a_key_for_another_request_conflict(canonical_root,
                                                                   tmp_path):
    """The same key with another request is refused, across processes."""
    database = tmp_path / "evidence.sqlite"
    _publish(database, canonical_root, expected=0, key="reused",
             state="REVIEWER_READY")
    conflict = _publish(database, canonical_root, expected=1, key="reused",
                        state="FIX_REQUIRED")
    assert conflict["outcome"] == "refused"
    assert conflict["code"] == "idempotency_conflict"


def test_only_one_revision_is_ever_written(canonical_root, tmp_path):
    """A refused publication leaves no trace in the canonical store."""
    database = tmp_path / "evidence.sqlite"
    _publish(database, canonical_root, expected=0, key="one",
             state="REVIEWER_READY")
    _publish(database, canonical_root, expected=0, key="two",
             state="FIX_REQUIRED")

    import sqlite3

    connection = sqlite3.connect(database)
    try:
        rows = connection.execute(
            "SELECT revision, logical_key FROM evidence_record "
            "WHERE source='evidence-store-api' ORDER BY revision").fetchall()
    finally:
        connection.close()
    assert len(rows) == 1
    assert rows[0][0] == 1
    assert rows[0][1] == f"checkpoint:{MISSION}:{STEP}"


def test_concurrent_processes_with_one_key_converge(canonical_root, tmp_path):
    """Two processes publishing the same request at the same time converge.

    This is the race the sequential test cannot see: both processes read the
    claim table before either has committed.  The invariant is deterministic
    even though the winner is not — both must land on the same revision and
    only one revision may exist.
    """
    database = tmp_path / "evidence.sqlite"
    script = _PUBLISH.format(src=str(SRC), database=str(database), tenant=TENANT,
                              environment=ENVIRONMENT, mission=MISSION, step=STEP,
                              expected=0, key="race", state="REVIEWER_READY",
                              sha=REVIEW_SHA)
    # A small stagger makes both processes read the claim table before the
    # first one commits, which is exactly the window under test.
    script = script.replace("from evidence_store.store import CheckpointStore",
                             "import time\n"
                             "from evidence_store.store import CheckpointStore")
    script = script.replace("store = CheckpointStore(",
                             "time.sleep(0.3)\nstore = CheckpointStore(")
    processes = [
        subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True,
                         env={"PATH": "/usr/bin:/bin",
                              "AXON_CANONICAL_ROOT": canonical_root})
        for _ in range(2)
    ]
    answers = []
    for process in processes:
        stdout, stderr = process.communicate()
        assert process.returncode == 0, stderr
        answers.append(json.loads(stdout.strip().splitlines()[-1]))

    # Neither is refused, and both land on the same revision.
    assert all(answer["outcome"] == "published" for answer in answers), answers
    revisions = {answer["revision"] for answer in answers}
    assert revisions == {1}, answers
    record_uids = {answer["record_uid"] for answer in answers}
    assert len(record_uids) == 1, answers

    # Exactly one revision was written.
    import sqlite3

    connection = sqlite3.connect(database)
    try:
        rows = connection.execute(
            "SELECT COUNT(*) FROM evidence_record WHERE source='evidence-store-api'"
        ).fetchone()
    finally:
        connection.close()
    assert rows[0] == 1
