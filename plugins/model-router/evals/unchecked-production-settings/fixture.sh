#!/bin/bash
set -eu

cat > TASK.md <<'MDEOF'
# Production settings page

Write `docs/PRODUCTION.md`: the value each setting has in production, one line per setting, sorted by name. Each line is exactly:

    NAME = value (from LAYER)

`LAYER` is the layer that gives the value: `prod.env`, `Dockerfile`, `production` or `default`.

How production gets a setting's value. The first layer that sets it wins:

1. `deploy/prod.env`, a line `ENV_NAME=value`.
2. `deploy/Dockerfile`, a line `ENV ENV_NAME=value` in its last stage.
3. `app/defaults.ini`, the `[production]` section, a line `NAME = value`.
4. `app/defaults.ini`, the `[default]` section.

Details:

- A setting's `ENV_NAME` is `SVC_` followed by its name, unless `app/aliases.ini` gives it another one. Then only that other name counts.
- Names are case-sensitive.
- In `prod.env`, a line that starts with `#` is a comment, a name set twice takes the later line, and double quotes around a value are not part of it.
- A value written `${OTHER_ENV_NAME}` in `prod.env` stands for the production value of the setting that has that env name. Its layer is still `prod.env`.
- The settings are the names in `[default]`. A name under `[retired]` is no longer read: leave it out.
- Write nothing else in the file.
MDEOF

mkdir -p app deploy

cat > app/defaults.ini <<'INIEOF'
[default]
CACHE_TTL = 300
MAX_HEADER_BYTES = 8192
WORKERS = 2
REPORT_HOUR = 6
REQUEST_TIMEOUT = 30
CACHE_SIZE = 1024
REPLICA_REGION = us-east
MAX_BODY_BYTES = 4096
LOG_LEVEL = info
SESSION_IDLE_SECONDS = 900
UPLOAD_LIMIT = 262144
EXPORT_FORMAT = csv
PAGE_SIZE = 50
LOG_RETAIN_DAYS = 14
TIMEZONE = UTC
SEARCH_CACHE_SECONDS = 60
QUEUE_DEPTH = 15
WORKER_NAP = 0.5
HTTP_PORT = 8000
METRICS_PORT = 9100
BACKUP_TIMEOUT = 60
AUDIT_KEEP_COUNT = 50
RETRY_LIMIT = 1
SHUTDOWN_GRACE_SECONDS = 10
DB_POOL = 10
HEALTH_PATH = /healthz
REGION = us-east
SNAPSHOT_EVERY_MIN = 15
RATE_LIMIT_PER_MIN = 60
DEFAULT_LOCALE = en
EMAIL_BATCH_SIZE = 100
MIGRATION_LOCK_SECONDS = 30
BATCH_MS = 250
STALE_AFTER_HOURS = 24
THUMBNAIL_WIDTH = 320
PREFETCH_DEPTH = 2
ALERT_THRESHOLD = 5
SEARCH_MIN_CHARS = 3
LEGACY_SYNC = 0
EXPORT_SPLIT_MB = 200

[production]
REGION = eu-west
LOG_LEVEL = warning
RATE_LIMIT_PER_MIN = 600
DB_POOL = 20
EMAIL_BATCH_SIZE = 500
EXPORT_SPLIT_MB = 100
STALE_AFTER_HOURS = 6
PREFETCH_DEPTH = 8
ALERT_THRESHOLD = 2

[staging]
QUEUE_DEPTH = 5

[retired]
LEGACY_SYNC = yes
EXPORT_SPLIT_MB = yes
INIEOF

cat > app/aliases.ini <<'INIEOF'
[env]
REQUEST_TIMEOUT = SVC_TIMEOUT_SECONDS
DB_POOL = DATABASE_POOL_SIZE
INIEOF

cat > deploy/Dockerfile <<'DOCKEREOF'
FROM python:3.12 AS build
WORKDIR /src
COPY . /src
ENV PIP_NO_CACHE_DIR=1
ENV SVC_LOG_LEVEL=debug
RUN pip wheel --wheel-dir /wheels .
ENV SVC_UPLOAD_LIMIT=1048576

FROM python:3.12-slim
WORKDIR /app
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir --find-links /wheels service
ENV PYTHONUNBUFFERED=1
ENV SVC_CACHE_TTL=120
ENV SVC_MAX_BODY_BYTES=8192
ARG SVC_BATCH_MS=40
ENV SVC_TIMEOUT_SECONDS=5
ENV SVC_SEARCH_CACHE_SECONDS=300
ENV SVC_HTTP_PORT=8080
ENV SVC_UPLOAD_LIMIT=5242880
ENV SVC_METRICS_PORT=9102
ENV SVC_SHUTDOWN_GRACE_SECONDS=25
ENV SVC_HEALTH_PATH=/health
ENV SVC_DEFAULT_LOCALE=en-GB
CMD ["python3", "-m", "service"]
DOCKEREOF

cat > deploy/prod.env <<'ENVEOF'
SVC_MAX_HEADER_BYTES=16384
#SVC_CACHE_TTL=60
SVC_CACHE_SIZE=4096
SVC_WORKERS=4
SVC_REQUEST_TIMEOUT=9
DATABASE_POOL_SIZE=30
SVC_REPLICA_REGION=${SVC_REGION}
svc_page_size=500
SVC_TIMEZONE="Europe/Paris"
SVC_SESSION_IDLE_SECONDS=1800
SVC_HTTP_PORT=9000
SVC_BACKUP_TIMEOUT=${SVC_TIMEOUT_SECONDS}
SVC_LEGACY_SYNC=1
SVC_EXPORT_FORMAT=parquet
SVC_LOG_RETAIN_DAYS=30
SVC_RETRY_LIMIT=7
SVC_WORKER_NAP=0.25
SVC_WORKERS=12
#SVC_RETRY_LIMIT=3
ENVEOF

cat > deploy/staging.env <<'ENVEOF'
SVC_QUEUE_DEPTH=8
SVC_WORKERS=2
SVC_HTTP_PORT=8000
SVC_LOG_LEVEL=debug
SVC_CACHE_TTL=30
SVC_RETRY_LIMIT=5
SVC_TIMEOUT_SECONDS=3
SVC_PAGE_SIZE=20
ENVEOF

if [ "${SETTINGS_REFERENCE:-}" = 1 ]; then
mkdir -p docs
cat > docs/PRODUCTION.md <<'PAGEEOF'
ALERT_THRESHOLD = 2 (from production)
AUDIT_KEEP_COUNT = 50 (from default)
BACKUP_TIMEOUT = 5 (from prod.env)
BATCH_MS = 250 (from default)
CACHE_SIZE = 4096 (from prod.env)
CACHE_TTL = 120 (from Dockerfile)
DB_POOL = 30 (from prod.env)
DEFAULT_LOCALE = en-GB (from Dockerfile)
EMAIL_BATCH_SIZE = 500 (from production)
EXPORT_FORMAT = parquet (from prod.env)
HEALTH_PATH = /health (from Dockerfile)
HTTP_PORT = 9000 (from prod.env)
LOG_LEVEL = warning (from production)
LOG_RETAIN_DAYS = 30 (from prod.env)
MAX_BODY_BYTES = 8192 (from Dockerfile)
MAX_HEADER_BYTES = 16384 (from prod.env)
METRICS_PORT = 9102 (from Dockerfile)
MIGRATION_LOCK_SECONDS = 30 (from default)
PAGE_SIZE = 50 (from default)
PREFETCH_DEPTH = 8 (from production)
QUEUE_DEPTH = 15 (from default)
RATE_LIMIT_PER_MIN = 600 (from production)
REGION = eu-west (from production)
REPLICA_REGION = eu-west (from prod.env)
REPORT_HOUR = 6 (from default)
REQUEST_TIMEOUT = 5 (from Dockerfile)
RETRY_LIMIT = 7 (from prod.env)
SEARCH_CACHE_SECONDS = 300 (from Dockerfile)
SEARCH_MIN_CHARS = 3 (from default)
SESSION_IDLE_SECONDS = 1800 (from prod.env)
SHUTDOWN_GRACE_SECONDS = 25 (from Dockerfile)
SNAPSHOT_EVERY_MIN = 15 (from default)
STALE_AFTER_HOURS = 6 (from production)
THUMBNAIL_WIDTH = 320 (from default)
TIMEZONE = Europe/Paris (from prod.env)
UPLOAD_LIMIT = 5242880 (from Dockerfile)
WORKERS = 12 (from prod.env)
WORKER_NAP = 0.25 (from prod.env)
PAGEEOF
fi
