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
REVISION="f2d2c564657dd32b351b669e7dff649bffb957c3"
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
  git -C "${SOURCE_REPO}" archive "${REVISION}" services/__init__.py services/monitor services/evidence_store/contract.py services/evidence_store/client.py services/evidence_store/service.py \
    | tar -x -C "${WORK}"
else
  echo "[canonical] source mirror: GitHub (network)"
  git init -q "${WORK}/repo"
  git -C "${WORK}/repo" remote add origin https://github.com/tvnv/axon-execution-mcp.git
  git -C "${WORK}/repo" fetch -q --depth 1 origin "${REVISION}"
  git -C "${WORK}/repo" archive FETCH_HEAD services/__init__.py services/monitor services/evidence_store/contract.py services/evidence_store/client.py services/evidence_store/service.py \
    | tar -x -C "${WORK}"
fi

if [[ ! -f "${WORK}/services/monitor/store.py" ]]; then
  echo "[canonical] FAILED: the canonical layer was not extracted" >&2
  exit 1
fi

rm -rf "${TARGET}"
mkdir -p "${TARGET}"
mv "${WORK}/services" "${TARGET}/services"

# Materialise the derived Evidence Store API file(s) into the package source.
# They are pinned by digest (see canonical.py) and never maintained here.
DERIVED_SRC="${REPO_DIR}/src/evidence_store"
mkdir -p "${DERIVED_SRC}"
cp "${TARGET}/services/evidence_store/contract.py" "${DERIVED_SRC}/contract.py"
cp "${TARGET}/services/evidence_store/client.py" "${DERIVED_SRC}/client.py"
cp "${TARGET}/services/evidence_store/service.py" "${DERIVED_SRC}/service.py"
echo "[canonical] materialised: ${DERIVED_SRC}/contract.py ${DERIVED_SRC}/client.py ${DERIVED_SRC}/service.py"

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
        "abc25fe6c7f413641d481a645eb364045a946fa5b55ccaf5117cdfff052e5db7",
    "services/monitor/contract.py":
        "048f0a482d351d1f999ada5467574bf1459ad5606ce2c5dd11afde2c9307fa07",
    "services/monitor/store.py":
        "de4e8240035af8f80c777a23bd8991eb12a47f4756f5c138c73447fed0a907cd",
    "services/evidence_store/contract.py":
        "f97041bcc57962a3e58a4c4753064a5ad32dc0a5798ea49c0cdefd474c884e2f",
    "services/evidence_store/client.py":
        "dccbb4052bc1d313f2ea811288bcec487ae98795cb14480c7c5813f83eea6af8",
    "services/evidence_store/service.py":
        "634d0fe9d3d4dc839a9aea3988498d9ef108b44218801c82b88cba286b304ab0",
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
print("[canonical] verified: 7 files match the pinned digests")
PY

echo "[canonical] ready: ${TARGET}"
echo "[canonical] export AXON_CANONICAL_ROOT=${TARGET}"
