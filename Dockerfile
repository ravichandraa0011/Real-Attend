# syntax=docker/dockerfile:1

# ---------------------------------------------------------------------------
# Stage 1: Builder — install dependencies into an isolated wheelhouse / venv
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt requirements.prod.txt ./
RUN pip install --upgrade pip && \
    pip install -r requirements.txt -r requirements.prod.txt

# ---------------------------------------------------------------------------
# Stage 2: Runtime — minimal non-root production image
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8080

# Install curl only for container healthcheck, then clean apt cache
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/* && \
    groupadd --system --gid 1001 realattend && \
    useradd --system --uid 1001 --gid realattend --create-home realattend

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=realattend:realattend . /app

RUN chmod +x /app/docker/entrypoint.sh /app/start_real_attend.sh && \
    mkdir -p /app/staticfiles /app/media && \
    chown -R realattend:realattend /app/staticfiles /app/media

USER realattend

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -fsS http://127.0.0.1:${PORT}/api/health/ || exit 1

ENTRYPOINT ["/app/docker/entrypoint.sh"]
