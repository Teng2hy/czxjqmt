#!/bin/bash
set -Eeo pipefail

COZE_WORKSPACE_PATH="${COZE_WORKSPACE_PATH:-$(pwd)}"

PORT=5000
API_PORT="${API_PORT:-8000}"
DEPLOY_RUN_PORT="${DEPLOY_RUN_PORT:-$PORT}"

cd "${COZE_WORKSPACE_PATH}"

# Start FastAPI backend in background
echo "Starting FastAPI backend on port ${API_PORT}..."
cd "${COZE_WORKSPACE_PATH}/backend" && API_PORT=${API_PORT} nohup python3 -m uvicorn main:app --host 0.0.0.0 --port ${API_PORT} > /app/work/logs/bypass//backend.log 2>&1 &
cd "${COZE_WORKSPACE_PATH}"
echo "Backend started."

sleep 3

# Start Next.js frontend
echo "Starting Next.js frontend on port ${DEPLOY_RUN_PORT}..."
API_PORT=${API_PORT} PORT=${DEPLOY_RUN_PORT} node dist/server.js
