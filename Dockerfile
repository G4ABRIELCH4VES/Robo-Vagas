# syntax=docker/dockerfile:1
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.17 /uv /bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend PATH="/app/.venv/bin:$PATH"
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev
COPY backend/jobhunter backend/jobhunter
ARG SERVICE
ENV SERVICE=${SERVICE}
RUN groupadd --system jobhunter && useradd --system --gid jobhunter --no-create-home jobhunter
USER jobhunter
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/actuator/health', timeout=4)" || exit 1
CMD ["python", "-m", "jobhunter"]

