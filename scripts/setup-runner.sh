#!/usr/bin/env bash
# Helper: register a GitHub Actions self-hosted runner on a Linux server.
# Usage:
#   export RUNNER_URL="https://github.com/YOUR_ORG/0dte"
#   export RUNNER_TOKEN="<registration-token from GitHub Settings > Actions > Runners>"
#   ./scripts/setup-runner.sh
set -euo pipefail

RUNNER_NAME="${RUNNER_NAME:-0dte-deploy}"
RUNNER_LABELS="${RUNNER_LABELS:-self-hosted,linux,0dte}"
RUNNER_DIR="${RUNNER_DIR:-/opt/actions-runner}"

if [[ -z "${RUNNER_URL:-}" || -z "${RUNNER_TOKEN:-}" ]]; then
  echo "Set RUNNER_URL and RUNNER_TOKEN before running."
  echo "Get a token from: GitHub repo → Settings → Actions → Runners → New self-hosted runner"
  exit 1
fi

sudo mkdir -p "${RUNNER_DIR}"
sudo chown "$(whoami):" "${RUNNER_DIR}"
cd "${RUNNER_DIR}"

if [[ ! -f ./config.sh ]]; then
  curl -fsSL -o actions-runner-linux-x64.tar.gz \
    https://github.com/actions/runner/releases/download/v2.329.0/actions-runner-linux-x64-2.329.0.tar.gz
  tar xzf actions-runner-linux-x64.tar.gz
fi

./config.sh --url "${RUNNER_URL}" --token "${RUNNER_TOKEN}" \
  --name "${RUNNER_NAME}" --labels "${RUNNER_LABELS}" --unattended

sudo ./svc.sh install
sudo ./svc.sh start

echo "Runner installed. Verify in GitHub → Settings → Actions → Runners."
