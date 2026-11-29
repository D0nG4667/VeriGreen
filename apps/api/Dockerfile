FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /uvx /bin/

WORKDIR /app
ENV REPO_ROOT=/app
COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY apps/api ./apps/api
COPY docs/ontology ./docs/ontology
COPY data/processed/inclusion_model.joblib /app/data/processed/inclusion_model.joblib
COPY data/processed/efficiency_model.joblib /app/data/processed/efficiency_model.joblib
COPY data/processed/country_latest_quadrant.json /app/data/processed/country_latest_quadrant.json
COPY data/processed/data_quality_report.json /app/data/processed/data_quality_report.json
COPY data/gold/executive_metrics.json /app/data/gold/executive_metrics.json

RUN uv sync --frozen --no-dev --package verigreen-api

EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "verigreen_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
