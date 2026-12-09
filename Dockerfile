FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEPOT2_STATE=/data/depot \
    DEPOT2_BACKUP=off

RUN apt-get update \
    && apt-get install -y --no-install-recommends bash git nginx-light tini \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 depot \
    && useradd --uid 10001 --gid depot --create-home depot \
    && mkdir /data \
    && chown depot:depot /data

WORKDIR /app

# Use the checkout directly, just like the documented local installation.
COPY depot2/ ./depot2/
COPY examples/demo/ ./examples/demo/
COPY docker/ ./docker/
COPY README.md LICENSE NOTICE pyproject.toml ./

# Optional drivers only: the default image needs neither embeddings nor a remote database.
ARG DEPOT2_EXTRAS=""
RUN if [ -n "$DEPOT2_EXTRAS" ]; then pip install --no-cache-dir ".[${DEPOT2_EXTRAS}]"; fi

USER depot

EXPOSE 8765

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python3", "/app/docker/healthcheck.py"]

ENTRYPOINT ["/usr/bin/tini", "--", "/bin/bash", "/app/docker/entrypoint.sh"]
CMD ["demo"]
