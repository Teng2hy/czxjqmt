# ──────────────────────────────────────────────
# Backend
# ──────────────────────────────────────────────
FROM python:3.12-slim AS backend-base

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

# ──────────────────────────────────────────────
# Frontend - build stage
# ──────────────────────────────────────────────
FROM node:20-alpine AS frontend-builder

WORKDIR /app

RUN corepack enable && corepack prepare pnpm@9 --activate

COPY package.json pnpm-lock.yaml* ./
RUN pnpm install --frozen-lockfile || pnpm install

COPY . .

# Build API port for proxy
ENV API_PORT=8000
ENV NEXT_TELEMETRY_DISABLED=1

RUN pnpm next build
RUN pnpm tsup src/server.ts --format cjs --platform node --target node20 --outDir dist --no-splitting --no-minify

# ──────────────────────────────────────────────
# Frontend - production
# ──────────────────────────────────────────────
FROM node:20-alpine AS frontend

WORKDIR /app

RUN corepack enable && corepack prepare pnpm@9 --activate

COPY --from=frontend-builder /app/package.json ./
COPY --from=frontend-builder /app/node_modules ./node_modules
COPY --from=frontend-builder /app/.next ./.next
COPY --from=frontend-builder /app/dist ./dist
COPY --from=frontend-builder /app/public ./public
COPY --from=frontend-builder /app/next.config.ts ./
COPY --from=frontend-builder /app/tsconfig.json ./

ENV NODE_ENV=production
ENV API_PORT=8000
EXPOSE 5000

CMD ["node", "dist/server.js"]

# ──────────────────────────────────────────────
# Worker - reuses backend image
# ──────────────────────────────────────────────
FROM backend-base AS worker

CMD ["celery", "-A", "app.workers.celery_app", "worker", "--loglevel=info", "--concurrency=2"]
