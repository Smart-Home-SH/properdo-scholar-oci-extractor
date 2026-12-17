FROM python:3.12-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY alembic ./alembic
COPY alembic.ini ./

RUN uv sync --frozen --no-cache

RUN groupadd --system app && useradd --system --gid app --home /app app \
    && chown -R app:app /app

USER app

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 5454


CMD ["sh", "-c", "exec uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-5454}"]
