FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    AUTH_DATA_DIR=/app/data/auth

WORKDIR /app

COPY services/api/requirements.txt /tmp/requirements.txt

RUN python -m pip install -r /tmp/requirements.txt \
    && python -m pip check

RUN groupadd --gid 10001 brasaland \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin brasaland

COPY services/ /app/services/
COPY data/pipelines/ /app/data/pipelines/
COPY docs/telemetry/event-schemas.json /app/docs/telemetry/event-schemas.json

RUN mkdir -p /app/data/async_uploads /app/data/auth /app/data/beat \
    && chown -R brasaland:brasaland /app/data/async_uploads /app/data/auth /app/data/beat \
    && chmod 700 /app/data/async_uploads /app/data/auth /app/data/beat

USER brasaland

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
