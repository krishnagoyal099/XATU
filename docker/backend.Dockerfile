# XATU backend — FastAPI + embedded Relate graph database.
#
# NOTE ON RELATE WHEELS:
# relate-db 1.6.0 ships prebuilt native wheels (verified on Windows cp313).
# This image assumes a manylinux wheel exists for the python:3.13-slim tag.
# If `pip install` fails with "no matching distribution", check the files
# section on PyPI for available Linux wheels and switch the base tag to a
# Python version that has one (e.g. python:3.12-slim). Do NOT fall back to
# a different database.

FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Data directories are created here so that named Docker volumes inherit
# the appuser ownership on first mount.
RUN mkdir -p /app/data/relate_store /app/data/uploads /app/data/sample_documents

# Install dependencies first for layer caching.
COPY backend/requirements.txt /app/backend/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/backend/requirements.txt

# Application code + CLI scripts (seed/reset).
COPY backend/ /app/backend/
COPY scripts/ /app/scripts/

# Non-root runtime user.
RUN useradd --create-home --shell /usr/sbin/nologin appuser \
    && chown -R appuser:appuser /app
USER appuser

# Absolute container paths (override any host configuration).
ENV RELATE_STORE_PATH=/app/data/relate_store \
    UPLOAD_DIR=/app/data/uploads \
    SAMPLE_DOCS_DIR=/app/data/sample_documents \
    WORKSPACE_NAME="XATU Workspace"

WORKDIR /app/backend

EXPOSE 8000

# Real healthcheck: hits the endpoint that executes actual Cypher.
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"

# Exactly one worker: Relate holds an exclusive file lock per store.
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
