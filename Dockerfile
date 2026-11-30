# Single container: builds the PWA, serves it + the API from FastAPI (one origin: SSE, /media, no CORS).
# Local: `docker compose up --build` (port 8000). Free hosts: Hugging Face Spaces (Docker, app_port 8000) or Render.
# Runs as any user (HF Spaces uses uid 1000): all runtime writes go to /data, which is world-writable.

FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/ ./
COPY --from=web /web/dist /app/frontend/dist
ENV FRONTEND_DIST=/app/frontend/dist \
    DATABASE_URL=sqlite:////data/notesmate.db \
    AUDIO_DIR=/data/audio \
    DEMO_MODE=true \
    PORT=8000
RUN mkdir -p /data/audio && chmod -R 777 /data
EXPOSE 8000
CMD ["sh", "-c", "exec /app/backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
