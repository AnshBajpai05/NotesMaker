# Single container: builds the PWA, serves it + the API from FastAPI (one origin: SSE, /media, no CORS).
# Free hosts: Render (free web service) or Hugging Face Spaces (Docker, set PORT=7860).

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
RUN mkdir -p /data/audio
EXPOSE 8000
CMD ["sh", "-c", "uv run --no-dev uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
