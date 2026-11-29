#!/bin/bash
set -eu

{
  cat <<'PYEOF'
"""Shared settings for the demo client. Each service reads its own block."""

API_BASE_URL = "https://api.example.test"
DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3
PAGE_SIZE = 50
CACHE_TTL_SECONDS = 300
LOG_LEVEL = "INFO"
PYEOF
  i=0
  for name in AUTH BATCH BILLING CACHE CATALOG EXPORT FEED GATEWAY IMPORT INVENTORY JOBS LEDGER MAIL NOTIFY ORDERS \
              PAYMENTS QUEUE REPORTS SEARCH SHIPPING TASKS UPLOADS WEBHOOKS WORKERS; do
    host=$(printf '%s' "$name" | tr 'A-Z' 'a-z')
    cat <<PYEOF

# $name service
${name}_HOST = "$host.internal.example.test"
${name}_PORT = $((8000 + i))
${name}_TIMEOUT = $((10 + i))
${name}_RETRIES = $((2 + i % 4))
${name}_POOL_SIZE = $((5 + i))
${name}_BACKOFF_SECONDS = $((1 + i % 5))
${name}_MAX_PAYLOAD_BYTES = $((1024 * (i + 1)))
${name}_LOG_LEVEL = "INFO"
${name}_RATE_LIMIT_PER_MINUTE = $((60 * (i + 1)))
${name}_CIRCUIT_BREAKER_THRESHOLD = $((3 + i % 6))
${name}_REGION = "eu-west-$((1 + i % 3))"
${name}_ENABLED = True
PYEOF
    i=$((i + 1))
  done
} > settings.py

cat > README.md <<'MDEOF'
# Demo client

Shared settings live in settings.py.
Edit the values there, not in the client code.
MDEOF
