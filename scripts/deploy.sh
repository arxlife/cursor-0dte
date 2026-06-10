#!/usr/bin/env bash
set -euo pipefail

DEPLOY_DIR="${DEPLOY_DIR:-/opt/0dte}"
REPO_ROOT="${GITHUB_WORKSPACE:-$(cd "$(dirname "$0")/.." && pwd)}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.yml}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:47823/api/health}"
HEALTH_RETRIES="${HEALTH_RETRIES:-30}"

echo "==> Deploying 0DTE engine to ${DEPLOY_DIR}"

mkdir -p "${DEPLOY_DIR}"

rsync -a --delete \
  --exclude '.git' \
  --exclude '.venv' \
  --exclude 'venv' \
  --exclude '__pycache__' \
  --exclude '.pytest_cache' \
  --exclude '*.pyc' \
  "${REPO_ROOT}/" "${DEPLOY_DIR}/"

cd "${DEPLOY_DIR}"

if [[ ! -f .env ]]; then
  echo "ERROR: ${DEPLOY_DIR}/.env not found."
  echo "Create it on the server from .env.example before deploying."
  exit 1
fi

echo "==> Building image"
docker compose -f "${COMPOSE_FILE}" build

echo "==> Starting containers"
docker compose -f "${COMPOSE_FILE}" up -d --remove-orphans

echo "==> Waiting for health check"
for i in $(seq 1 "${HEALTH_RETRIES}"); do
  if curl -sf "${HEALTH_URL}" >/dev/null; then
    echo "Deploy healthy (${HEALTH_URL})"
    docker compose -f "${COMPOSE_FILE}" ps
    exit 0
  fi
  sleep 2
done

echo "ERROR: Health check failed"
docker compose -f "${COMPOSE_FILE}" logs --tail=80
exit 1
