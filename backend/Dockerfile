FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv

COPY pyproject.toml ./
COPY app ./app
RUN pip install . && useradd --create-home --uid 10001 api

COPY alembic.ini entrypoint.sh ./
COPY alembic ./alembic
RUN sed -i 's/\r$//' entrypoint.sh && chmod +x entrypoint.sh

USER api
EXPOSE 8000
# Migrates the database, then starts the API.
CMD ["./entrypoint.sh"]
