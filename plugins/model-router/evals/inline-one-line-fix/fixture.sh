#!/bin/bash
set -eu

cat > settings.py <<'PYEOF'
API_BASE_URL = "https://api.example.test"
DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3
PAGE_SIZE = 50
CACHE_TTL_SECONDS = 300
LOG_LEVEL = "INFO"
PYEOF

cat > README.md <<'MDEOF'
# Demo client

Shared settings live in settings.py.
Edit the values there, not in the client code.
MDEOF
