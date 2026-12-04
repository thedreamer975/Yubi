# syntax=docker/dockerfile:1
FROM python:3.12.6-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.lock pyproject.toml README.md ./
COPY src ./src

RUN pip install --require-hashes -r requirements.lock && \
    pip install --no-deps --no-build-isolation .

FROM python:3.12.6-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PATH="/opt/venv/bin:$PATH"

RUN groupadd --system appuser && \
    useradd --system --gid appuser --create-home appuser && \
    mkdir -p /app/outputs && \
    chown -R appuser:appuser /app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appuser src ./src

USER appuser

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import spreadconformal; print(spreadconformal.__version__)"]

CMD ["python", "-m", "spreadconformal.cli", "run"]
