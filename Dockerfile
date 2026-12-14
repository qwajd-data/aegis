FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AEGIS_ROOT=/app \
    AEGIS_HOST=0.0.0.0 \
    AEGIS_LLM_MODE=fake \
    AEGIS_DATA_BACKEND=duckdb \
    AEGIS_RAG_MODE=local

RUN useradd --create-home --uid 10001 aegis
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY data ./data
COPY site ./site
RUN pip install --no-cache-dir .
USER aegis
EXPOSE 8080
CMD ["aegis"]
