"""Shared fixtures of the Evidence Store API v1 test suite.

The tests are hermetic: they use an in-memory canonical store, the pinned
canonical layer and a loopback HTTP server on an ephemeral port.  No
network, no spend, no external service.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from evidence_store.canonical import (  # noqa: E402
    CANONICAL_REVISION,
    CanonicalUnavailable,
    resolve_canonical_root,
)
from evidence_store.service import serve  # noqa: E402
from evidence_store.store import CheckpointStore  # noqa: E402

TENANT = "tvnv/axon-execution-mcp"
ENVIRONMENT = "DEV"
MISSION = "monitor-autonomy-20261130"
STEP = "REVIEWER"
#: The review SHA of the #770 / #819 integration, named by #45.
REVIEW_SHA = "ba1cf9e84a42517354e241fa36119d407b0e47d6"


def _canonical_root() -> str:
    explicit = os.environ.get("AXON_CANONICAL_ROOT")
    try:
        pin = resolve_canonical_root(explicit)
    except CanonicalUnavailable as exc:
        # The suite MUST fail, not skip: a skipped suite exits 0 and would
        # let a drifting canonical layer pass unnoticed.  Materialise the pin
        # with scripts/fetch-canonical.sh and export AXON_CANONICAL_ROOT.
        pytest.fail(
            "the canonical evidence layer is not pinned: " + str(exc)
            + " — run evidence-store/scripts/fetch-canonical.sh and export "
              "AXON_CANONICAL_ROOT=<vendor/axon-execution-mcp>"
        )
    return str(pin.root)


@pytest.fixture(scope="session")
def canonical_root() -> str:
    return _canonical_root()


@pytest.fixture()
def store(canonical_root: str) -> CheckpointStore:
    instance = CheckpointStore(":memory:", canonical_root=canonical_root)
    try:
        yield instance
    finally:
        instance.close()


@pytest.fixture()
def server(canonical_root: str):
    instance = CheckpointStore(":memory:", canonical_root=canonical_root)
    httpd = serve(instance, host="127.0.0.1", port=0)
    import threading

    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = httpd.server_address[:2]
        yield f"http://{host}:{port}", instance
    finally:
        httpd.shutdown()
        httpd.server_close()
        instance.close()


@pytest.fixture()
def client(server):
    from evidence_store.client import EvidenceStoreClient

    base_url, _ = server
    return EvidenceStoreClient(base_url)


def publish_request(**overrides):
    """A valid publication request for the #770 / #819 checkpoint."""
    body = {
        "tenant": TENANT,
        "environment": ENVIRONMENT,
        "mission_id": MISSION,
        "step_id": STEP,
        "expected_revision": 0,
        "idempotency_key": "publish-1",
        "state": "REVIEWER_READY",
        "role": "REVIEWER",
        "session_id": "ses_dc84501ddffeX4VuWE6Klx7m05",
        "sha": REVIEW_SHA,
        "next_action": "resume_reviewer",
        "budget_remaining_seconds": 25506.67065,
        "evidence_refs": [{"id": "evidence-770"}],
        "lot": "wqb-0e705704513b5d883f66312c54ffb878",
        "attempt": 1,
        "native_ref": "https://github.com/tvnv/axon-execution-mcp/pull/819",
        "publisher": "opencode",
    }
    body.update(overrides)
    from evidence_store.contract import PublishRequest

    return PublishRequest.from_mapping(body)


__all__ = [
    "CANONICAL_REVISION",
    "ENVIRONMENT",
    "MISSION",
    "REVIEW_SHA",
    "STEP",
    "TENANT",
    "publish_request",
]
