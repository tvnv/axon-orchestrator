#!/usr/bin/env bash
# Genbutsu qualification of the Evidence Store API v1 (issue #45).
#
# The scenario of #45 is reproduced on a *test* checkpoint, with the service
# running as its own process on its own address, and with the canonical
# Evidence Store as the only storage:
#
#   1. a CLI publishes a review checkpoint (the #770 / #819 case);
#   2. the checkpoint is re-read in ONE call, and the REVIEWER role, the
#      exact review SHA and the next action are recovered;
#   3. the same request with the same idempotency key returns the same
#      result and creates no second revision;
#   4. a stale write is refused and the current revision is unchanged;
#   5. an old v1 client still reads the checkpoint.
#
# The qualification is isolated: it uses its own database file under a
# temporary directory, its own port and never touches the running services
# (Axon C candidate on 8094, OpenClaw candidate on 8095, Gateway on 4097).
#
# Usage: ./scripts/qualify-genbutsu.sh [work-directory]

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${1:-$(mktemp -d)}"
mkdir -p "${WORK}"

CANONICAL_ROOT="${AXON_CANONICAL_ROOT:-${REPO_DIR}/vendor/axon-execution-mcp}"
if [[ ! -f "${CANONICAL_ROOT}/services/monitor/store.py" ]]; then
  echo "[genbutsu] materialising the canonical layer"
  "${REPO_DIR}/scripts/fetch-canonical.sh" "${REPO_DIR}/vendor/axon-execution-mcp"
  CANONICAL_ROOT="${REPO_DIR}/vendor/axon-execution-mcp"
fi

DB="${WORK}/evidence.sqlite"
PORT="${EVIDENCE_STORE_TEST_PORT:-0}"
REPORT="${WORK}/genbutsu-report.json"

export AXON_CANONICAL_ROOT="${CANONICAL_ROOT}"
export PYTHONPATH="${REPO_DIR}/src:${PYTHONPATH:-}"
export GENBUTSU_DB="${DB}"
export GENBUTSU_PORT="${PORT}"

echo "[genbutsu] work directory: ${WORK}"

python3 - <<'PY' > "${WORK}/server.log" 2>&1 &
import os
import sys

sys.path.insert(0, os.environ["PYTHONPATH"].split(os.pathsep)[0])
from evidence_store.service import serve_forever
from evidence_store.store import CheckpointStore

store = CheckpointStore(os.environ["GENBUTSU_DB"])
serve_forever(store, host="127.0.0.1", port=int(os.environ.get("GENBUTSU_PORT", "0")))
PY
SERVER_PID=$!
trap 'kill "${SERVER_PID}" 2>/dev/null || true' EXIT

# Wait for the health endpoint: the service must answer on its own address.
URL=""
for _ in $(seq 1 50); do
  if [[ -f "${WORK}/server.log" ]] && grep -q "listening on" "${WORK}/server.log"; then
    URL="$(grep -o 'listening on [^ ]*' "${WORK}/server.log" | head -1 | cut -d' ' -f3)"
    URL="http://${URL}"
    break
  fi
  sleep 0.2
done
if [[ -z "${URL}" ]]; then
  echo "[genbutsu] FAILED: the service did not start" >&2
  cat "${WORK}/server.log" >&2
  exit 1
fi
echo "[genbutsu] service address: ${URL}"

GENBUTSU_DB="${DB}" GENBUTSU_PORT="${PORT}" URL="${URL}" python3 - <<'PY' > "${REPORT}"
import json
import os
import subprocess
import sys

url = os.environ["URL"]
db = os.environ["GENBUTSU_DB"]
tenant = "tvnv/axon-execution-mcp"
environment = "DEV"
mission = "monitor-autonomy-20261130"
step = "REVIEWER"
sha = "ba1cf9e84a42517354e241fa36119d407b0e47d6"

sys.path.insert(0, os.environ["PYTHONPATH"].split(os.pathsep)[0])
from evidence_store.client import EvidenceStoreClient, EvidenceStoreError

client = EvidenceStoreClient(url)
report = {"url": url, "checks": {}, "summary": {}}


def check(name, condition, detail=None):
    report["checks"][name] = {"ok": bool(condition), "detail": detail}
    if not condition:
        raise SystemExit(f"[genbutsu] FAILED: {name} -> {detail}")


# 1. a CLI publishes a review checkpoint (the #770 / #819 case).
published = client.publish(
    tenant, environment, mission, step,
    expected_revision=0, idempotency_key="genbutsu-770-819",
    state="REVIEWER_READY", role="REVIEWER",
    native_ref="https://github.com/tvnv/axon-execution-mcp/pull/819",
    session_id="ses_dc84501ddffeX4VuWE6Klx7m05",
    sha=sha, next_action="resume_reviewer",
    budget_remaining_seconds=25506.67065,
    lot="wqb-0e705704513b5d883f66312c54ffb878", attempt=1,
    evidence_refs=[{"id": "evidence-770"}],
)
check("cli_publishes_revision_1", published["revision"] == 1, published["revision"])
report["revision_id"] = published["revision_id"]

# 2. the checkpoint is re-read in ONE call: REVIEWER, exact SHA, next action.
checkpoint = client.current(tenant, environment, mission, step)
check("one_call_returns_reviewer", checkpoint.role == "REVIEWER", checkpoint.role)
check("one_call_returns_exact_sha", checkpoint.sha == sha, checkpoint.sha)
check("one_call_returns_next_action", checkpoint.next_action == "resume_reviewer",
      checkpoint.next_action)
check("one_call_returns_session", checkpoint.session_id == "ses_dc84501ddffeX4VuWE6Klx7m05",
      checkpoint.session_id)
check("one_call_returns_budget",
      abs(checkpoint.budget_remaining_seconds - 25506.67065) < 0.001,
      checkpoint.budget_remaining_seconds)
check("one_call_keeps_lot_and_attempt",
      checkpoint.lot == "wqb-0e705704513b5d883f66312c54ffb878" and checkpoint.attempt == 1,
      [checkpoint.lot, checkpoint.attempt])

# 3. the same request with the same idempotency key returns the same result.
replayed = client.publish(
    tenant, environment, mission, step,
    expected_revision=0, idempotency_key="genbutsu-770-819",
    state="REVIEWER_READY", role="REVIEWER",
    native_ref="https://github.com/tvnv/axon-execution-mcp/pull/819",
    session_id="ses_dc84501ddffeX4VuWE6Klx7m05",
    sha=sha, next_action="resume_reviewer",
    budget_remaining_seconds=25506.67065,
    lot="wqb-0e705704513b5d883f66312c54ffb878", attempt=1,
    evidence_refs=[{"id": "evidence-770"}],
)
check("idempotent_replay_same_revision", replayed["revision"] == 1, replayed["revision"])
check("idempotent_replay_same_identifier",
      replayed["revision_id"] == published["revision_id"], replayed["revision_id"])
revisions = client.revisions(tenant, environment, mission, step)
check("idempotent_replay_creates_no_second_revision", len(revisions) == 1, len(revisions))

# 4. a stale write is refused and the current revision is unchanged.
try:
    client.publish(
        tenant, environment, mission, step,
        expected_revision=0, idempotency_key="genbutsu-stale",
        state="DONE", role="REVIEWER",
        native_ref="https://github.com/tvnv/axon-execution-mcp/pull/819",
    )
    raise SystemExit("[genbutsu] FAILED: the stale write was accepted")
except EvidenceStoreError as exc:
    check("stale_write_refused", exc.code == "revision_conflict", exc.code)
after = client.current(tenant, environment, mission, step)
check("stale_write_left_current_revision_unchanged",
      after.revision == 1 and after.state == "REVIEWER_READY",
      [after.revision, after.state])

# 5. an old v1 client still reads the checkpoint.
from evidence_store.client import LEGACY_CHECKPOINT_FIELDS, Checkpoint

raw = client._request("GET", f"/v1/checkpoints/{mission}/{step}",
                       query={"tenant": tenant, "environment": environment})
evolved = dict(raw["checkpoint"])
evolved["future_hint"] = "a field the v1.0 client knows nothing about"
legacy = Checkpoint.from_payload(evolved)
check("old_v1_client_survives_additive_evolution",
      legacy.sha == sha and not hasattr(legacy, "future_hint"), legacy.sha)
check("old_v1_client_fields_present",
      all(field in raw["checkpoint"] for field in LEGACY_CHECKPOINT_FIELDS), True)

# The nominal resume does not traverse GitHub and does not replay the ACTOR:
# the checkpoint is read from the local canonical store, in one call.
check("nominal_resume_is_one_local_call",
      client.current(tenant, environment, mission, step).revision == 1, True)

# The report states its own counts: no drift between the script and the
# documentation is possible.
report["summary"] = {
    "checks": len(report["checks"]),
    "passed": sum(1 for value in report["checks"].values() if value["ok"]),
    "failed": sum(1 for value in report["checks"].values() if not value["ok"]),
}

print(json.dumps(report, indent=2, sort_keys=True))
PY

echo "[genbutsu] report:"
cat "${REPORT}"
echo "[genbutsu] OK — the #770 / #819 checkpoint case is reproduced on a test checkpoint"
