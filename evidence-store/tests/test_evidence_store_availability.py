"""Independence and availability of the Evidence Store API (issue #45).

The API is a **dedicated NUC process**: it must stay available while Axon
or the Gateway is restarted or updated.  These tests prove that property
*structurally* — the service holds no dependency on them — rather than by
stopping a running service, which the mandate forbids.

They also prove that the API survives its own restart: the checkpoint
published before the restart is still there afterwards, because the canonical
store is the durable storage and not the process memory.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from conftest import ENVIRONMENT, MISSION, REVIEW_SHA, STEP, TENANT

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"


def test_the_api_does_not_import_axon_or_the_gateway(canonical_root):
    """The service must not depend on Axon or on the Gateway."""
    code = (
        f"import sys; sys.path.insert(0, {str(SRC)!r});\n"
        "import evidence_store\n"
        "from evidence_store import service, store, client, contract, canonical\n"
        "forbidden = [m for m in sys.modules\n"
        "             if m.split('.')[0] in ('fastmcp', 'httpx', 'psycopg', 'mcp',\n"
        "                                    'starlette', 'uvicorn', 'axon_execution')]\n"
        "print(','.join(sorted(forbidden)))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True,
        env={"PATH": "/usr/bin:/bin", "AXON_CANONICAL_ROOT": canonical_root},
    )
    assert result.stdout.strip() == "", (
        "the API must not pull Axon or Gateway dependencies, got: "
        + result.stdout.strip()
    )


def test_the_api_sources_do_not_mention_axon_or_gateway_services():
    """No source file references an Axon or Gateway endpoint."""
    forbidden = ("127.0.0.1:8094", "127.0.0.1:8095", "127.0.0.1:4097",
                 "127.0.0.1:4098", "localhost:8094", "localhost:4097")
    for path in sorted(SRC.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for marker in forbidden:
            assert marker not in text, f"{path.name} references {marker}"


def test_the_api_survives_its_own_restart(canonical_root, tmp_path):
    """A restart of the API does not lose the published checkpoint.

    The canonical store is the durable storage: the process memory holds
    nothing.  The API is therefore available again on the same address as
    soon as it is started again.
    """
    database = tmp_path / "evidence.sqlite"
    script = f"""
import sys; sys.path.insert(0, {str(SRC)!r});
from evidence_store.service import serve
from evidence_store.store import CheckpointStore
from evidence_store.client import EvidenceStoreClient
import threading, json
store = CheckpointStore({str(database)!r})
srv = serve(store, host='127.0.0.1', port=0)
threading.Thread(target=srv.serve_forever, daemon=True).start()
host, port = srv.server_address[:2]
client = EvidenceStoreClient('http://%s:%d' % (host, port))
if {{publish}}:
    client.publish({TENANT!r}, {ENVIRONMENT!r}, {MISSION!r}, {STEP!r},
                   expected_revision=0, idempotency_key='restart-1',
                   state='REVIEWER_READY', role='REVIEWER', sha={REVIEW_SHA!r},
                   next_action='resume_reviewer',
                   native_ref='https://github.com/tvnv/axon-execution-mcp/pull/819')
checkpoint = client.current({TENANT!r}, {ENVIRONMENT!r}, {MISSION!r}, {STEP!r})
print(json.dumps({{'role': checkpoint.role, 'sha': checkpoint.sha,
                   'next_action': checkpoint.next_action,
                   'revision': checkpoint.revision}}))
srv.shutdown(); srv.server_close(); store.close()
"""

    def run(publish: bool) -> dict:
        # The publish flag is substituted into the script itself, so the
        # "no publish" variant really only reads what the first run left.
        result = subprocess.run(
            [sys.executable, "-c", script.replace("{publish}", repr(publish))],
            capture_output=True, text=True, check=True,
            env={"PATH": "/usr/bin:/bin", "AXON_CANONICAL_ROOT": canonical_root},
        )
        return json.loads(result.stdout.strip().splitlines()[-1])

    published = run(True)
    assert published["role"] == "REVIEWER"
    assert published["sha"] == REVIEW_SHA
    assert published["next_action"] == "resume_reviewer"
    assert published["revision"] == 1

    # The API is restarted: a fresh process, the same durable storage.
    after_restart = run(False)
    assert after_restart == published


def test_the_api_needs_no_third_party_dependency():
    """The API runs on the standard library alone."""
    code = (
        f"import sys; sys.path.insert(0, {str(SRC)!r});\n"
        "import evidence_store\n"
        "from evidence_store import service, store, client, contract, canonical\n"
        "third_party = [m for m in sys.modules\n"
        "                if getattr(sys.modules[m], '__file__', '') and\n"
        "                'site-packages' in\n"
        "                (getattr(sys.modules[m], '__file__', '') or '')]\n"
        "print(','.join(sorted({m.split('.')[0] for m in third_party})))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, check=True,
        env={"PATH": "/usr/bin:/bin",
             "AXON_CANONICAL_ROOT": str(REPO_ROOT / "vendor" / "axon-execution-mcp")},
    )
    assert result.stdout.strip() == "", (
        "the API must not need a third-party package, got: " + result.stdout.strip()
    )
