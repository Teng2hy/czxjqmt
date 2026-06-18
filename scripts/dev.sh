#!/bin/bash
set -Eeo pipefail

PORT=5000
API_PORT="${API_PORT:-8000}"
COZE_WORKSPACE_PATH="${COZE_WORKSPACE_PATH:-$(pwd)}"
DEPLOY_RUN_PORT="${DEPLOY_RUN_PORT:-${PORT}}"

cd "${COZE_WORKSPACE_PATH}"

kill_port_if_listening() {
    local pids
    pids=$(ss -H -lntp 2>/dev/null | awk -v port="$1" '$4 ~ ":"port"$"' | grep -o 'pid=[0-9]*' | cut -d= -f2 | paste -sd' ' - || true)
    if [[ -z "${pids}" ]]; then
      echo "Port $1 is free."
      return
    fi
    echo "Port $1 in use by PIDs: ${pids} (SIGKILL)"
    echo "${pids}" | xargs -I {} kill -9 {} 2>/dev/null || true
    sleep 1
}

echo "Clearing ports before start."
kill_port_if_listening "${DEPLOY_RUN_PORT}"
kill_port_if_listening "${API_PORT}"

# Start FastAPI backend in background
echo "Starting FastAPI backend on port ${API_PORT}..."
cd "${COZE_WORKSPACE_PATH}/backend" && API_PORT=${API_PORT} nohup python3 -m uvicorn main:app --host 0.0.0.0 --port ${API_PORT} --reload > /app/work/logs/bypass//backend.log 2>&1 &
cd "${COZE_WORKSPACE_PATH}"
echo "Backend started."

# Wait for backend to start
sleep 3

# Start Next.js frontend
echo "Starting Next.js frontend on port ${DEPLOY_RUN_PORT}..."
API_PORT=${API_PORT} PORT=${DEPLOY_RUN_PORT} pnpm tsx watch src/server.ts
