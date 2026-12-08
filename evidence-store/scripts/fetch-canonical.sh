#!/usr/bin/env bash
# Materialise the canonical evidence layer pinned by the Evidence Store API v1.
#
# The API reuses the canonical store and contract of tvnv/axon-execution-mcp
# (issue #770).  This script extracts that layer at the *reviewed* revision
# into a local directory, read-only, so that neither the service nor its
# tests ever depend on a moving branch.
#
# Usage:
#   ./scripts/fetch-canonical.sh [target-directory]
#
# Default target: ./vendor/axon-execution-mcp
#
# The pin (repository, revision and per-file SHA-256) is declared in
# src/evidence_store/canonical.py and verified at import time.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="${1:-${REPO_DIR}/vendor/axon-execution-mcp}"

# The reviewed integration of #819 (P2 residual of #770), carried by dev.
REVISION="65424da5d2d0efd58887c682a978475ae3ba9e50"
# The review SHA named by the Genbutsu criteria of #45.
REVIEW_REVISION="ba1cf9e84a42517354e241fa36119d407b0e47d6"

echo "[canonical] revision: ${REVISION}"

WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

# Prefer a local mirror (no network) when one is configured.
SOURCE_REPO="${AXON_EXECUTION_MCP_REPO:-}"
if [[ -z "${SOURCE_REPO}" ]]; then
  for candidate in \
      "/home/van/axon/platform/axon-execution-mcp" \
      "${HOME}/axon/axon-execution-mcp" \
      "${REPO_DIR}/../../axon-execution-mcp"; do
    if [[ -d "${candidate}/.git" ]]; then
      SOURCE_REPO="$(cd "${candidate}" && pwd)"
      break
    fi
  done
fi

if [[ -n "${SOURCE_REPO}" ]]; then
  echo "[canonical] source mirror: ${SOURCE_REPO}"
  git -C "${SOURCE_REPO}" archive "${REVISION}" services/__init__.py services/monitor \
    | tar -x -C "${WORK}"
else
  echo "[canonical] source mirror: GitHub (network)"
  git init -q "${WORK}/repo"
  git -C "${WORK}/repo" remote add origin https://github.com/tvnv/axon-execution-mcp.git
  git -C "${WORK}/repo" fetch -q --depth 1 origin "${REVISION}"
  git -C "${WORK}/repo" archive FETCH_HEAD services/__init__.py services/monitor \
    | tar -x -C "${WORK}"
fi

if [[ ! -f "${WORK}/services/monitor/store.py" ]]; then
  echo "[canonical] FAILED: the canonical layer was not extracted" >&2
  exit 1
fi

rm -rf "${TARGET}"
mkdir -p "${TARGET}"
mv "${WORK}/services" "${TARGET}/services"

# Verify the extracted bytes against the pin declared in the API.
python3 - "${TARGET}" <<'PY'
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1])
expected = {
    "services/__init__.py":
        "c3f13c40ae919ef292bd4f3ae9e0def01091576eab026e1ddd1f98834e8e5825",
    "services/monitor/__init__.py":
        "8f3c4664c28c2ac082334a859f5390e72c2b5e515804847af5524a2844582d06",
    "services/monitor/contract.py":
        "048f0a482d351d1f999ada5467574bf1459ad5606ce2c5dd11afde2c9307fa07",
    "services/monitor/store.py":
        "de4e8240035af8f80c777a23bd8991eb12a47f4756f5c138c73447fed0a907cd",
}
for relative, digest in expected.items():
    path = root / relative
    if not path.is_file():
        raise SystemExit(f"[canonical] FAILED: missing {relative}")
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != digest:
        raise SystemExit(
            f"[canonical] FAILED: {relative} digest {actual} != pinned {digest}"
        )
print("[canonical] verified: 4 files match the pinned digests")
PY

echo "[canonical] ready: ${TARGET}"
echo "[canonical] export AXON_CANONICAL_ROOT=${TARGET}"
