# TrialBridge API — multi-stage Dockerfile
# Stage 1: build/install dependencies
# Stage 2: lean runtime image (non-root, no build tools)
#
# Build args:
#   INSTALL_EXTRAS  — space-separated extras, e.g. "chromadb sentence-transformers"
#   APP_VERSION     — stamped into the image label

ARG PYTHON_VERSION=3.12.9
ARG INSTALL_EXTRAS=""

# ---------------------------------------------------------------------------
# Stage 1 – dependency builder
# ---------------------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS builder

ARG INSTALL_EXTRAS

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

COPY requirements.txt ./
# Install core deps into a prefix so they can be copied cleanly to the runtime image.
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt && \
    if [ -n "${INSTALL_EXTRAS}" ]; then \
        pip install --no-cache-dir --prefix=/install ${INSTALL_EXTRAS}; \
    fi

# ---------------------------------------------------------------------------
# Stage 2 – runtime image
# ---------------------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS runtime

ARG APP_VERSION=0.1.0

LABEL org.opencontainers.image.title="TrialBridge API" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.description="TrialBridge clinical trial discovery backend" \
      org.opencontainers.image.source="https://github.com/Pranavgaikwad007/TRIALBRIDGE"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PATH="/install/bin:$PATH" \
    PYTHONPATH="/install/lib/python3.12/site-packages:/app"

# Copy installed packages from builder.
COPY --from=builder /install /install

WORKDIR /app

# Copy application source (order: least-changing first to maximise layer cache).
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

# Create a non-root user; chown the working directory and chroma persistence dir.
RUN useradd --uid 1001 --no-create-home --shell /sbin/nologin appuser && \
    mkdir -p /app/.chroma /app/logs && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

# Healthcheck — uses Python's built-in urllib so no curl/wget required.
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request, sys; \
        r = urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=4); \
        sys.exit(0 if r.status == 200 else 1)"

# Entrypoint: run migrations then start the server.
# In production, pass workers via UVICORN_WORKERS env var (default 1).
CMD ["sh", "-c", \
     "alembic upgrade head && \
      exec uvicorn app.main:app \
        --host 0.0.0.0 \
        --port 8000 \
        --workers ${UVICORN_WORKERS:-1} \
        --no-access-log \
        --forwarded-allow-ips '*'"]
