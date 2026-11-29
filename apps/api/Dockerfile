FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY apps/api ./apps/api
COPY docs/ontology ./docs/ontology

RUN uv sync --frozen --no-dev --package verigreen-api

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "verigreen_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
