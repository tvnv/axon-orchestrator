#!/usr/bin/env bash
# Install the dedicated Evidence Store API v1 service on the NUC (issue #45).
#
# The service is independent from Axon and from the Gateway: its own unit,
# its own stable address, its own lifecycle.  It stays available while Axon
# or the Gateway is restarted or updated; a failure of the NUC makes the API
# unavailable (hosting decision of tvnv/axon-execution-mcp#770).
#
# Usage (from a checkout of this repository) :
#   sudo ./deploy/install-evidence-store-nuc.sh
#
# Idempotent by construction.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

INSTALL_DIR="/opt/axon-evidence-store/evidence-store"
CANONICAL_DIR="/opt/axon-evidence-store/canonical/axon-execution-mcp"
DATA_DIR="/var/lib/axon-evidence-store"
ENV_DIR="/etc/axon-evidence-store"
ENV_FILE="${ENV_DIR}/evidence-store.env"
SERVICE_USER="axon-evidence-store"
SERVICE_FILE="axon-evidence-store.service"
HOST="${AXON_EVIDENCE_STORE_HOST:-127.0.0.1}"
PORT="${AXON_EVIDENCE_STORE_PORT:-8100}"

echo "[install] repository: ${REPO_DIR}"

# Dedicated system user: the service owns its data and nothing else.
if ! id -u "${SERVICE_USER}" >/dev/null 2>&1; then
  useradd --system --create-home --home-dir "${DATA_DIR}" "${SERVICE_USER}"
  echo "[install] created system user ${SERVICE_USER}"
fi

# The canonical evidence layer, pinned by digest (never a moving branch).
echo "[install] materialising the canonical evidence layer (pinned)"
mkdir -p "$(dirname "${CANONICAL_DIR}")"
"${REPO_DIR}/scripts/fetch-canonical.sh" "${CANONICAL_DIR}"

# The API itself.
echo "[install] deploying the API into ${INSTALL_DIR}"
mkdir -p "${INSTALL_DIR}"
# The venv of the RUNNING service must never be deleted by an update: the
# service would lose its interpreter.  The environment is rebuilt in place
# instead, and the unit is restarted only once the new code is in place.
rsync -a --delete --exclude '.git' --exclude 'vendor' --exclude 'data' \
  --exclude '__pycache__' --exclude '.pytest_cache' --exclude '.venv' \
  "${REPO_DIR}/" "${INSTALL_DIR}/"
cd "${INSTALL_DIR}"
if [[ ! -x ".venv/bin/python" ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -e .
fi

# The database of the canonical store.
mkdir -p "${DATA_DIR}"
chown -R "${SERVICE_USER}:${SERVICE_USER}" "${DATA_DIR}"
chmod 750 "${DATA_DIR}"

# Configuration: no secret is ever written here by this script.
mkdir -p "${ENV_DIR}"
if [[ ! -f "${ENV_FILE}" ]]; then
  cat > "${ENV_FILE}" <<EOF
# Evidence Store API v1 — configuration (DEV NUC)
# Aucun secret n'est stocké ici : l'API v1 n'expose pas d'authentification
# au niveau du transport et n'écoute que sur le loopback.
AXON_EVIDENCE_STORE_HOST=${HOST}
AXON_EVIDENCE_STORE_PORT=${PORT}
AXON_CANONICAL_ROOT=${CANONICAL_DIR}
EOF
  chmod 640 "${ENV_FILE}"
  chown root:"${SERVICE_USER}" "${ENV_FILE}"
  echo "[install] wrote ${ENV_FILE}"
fi

# The systemd unit.
install -m 0644 "${REPO_DIR}/deploy/${SERVICE_FILE}" "/etc/systemd/system/${SERVICE_FILE}"
systemctl daemon-reload
systemctl enable "${SERVICE_FILE}"
systemctl restart "${SERVICE_FILE}"

echo "[install] probing the stable address ${HOST}:${PORT}"
for _ in $(seq 1 30); do
  if curl -fsS "http://${HOST}:${PORT}/v1/health" >/dev/null 2>&1; then
    echo "[install] OK — the API answers on ${HOST}:${PORT}"
    curl -fsS "http://${HOST}:${PORT}/v1/health"
    echo
    exit 0
  fi
  sleep 1
done

echo "[install] FAILED — the API did not answer on ${HOST}:${PORT}" >&2
journalctl -u "${SERVICE_FILE}" -n 50 --no-pager >&2
exit 1
