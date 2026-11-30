---
type: regex
target: { source: file, path: settings.py }
pattern: '(?<![\s\S])(?=[\s\S]*^API_BASE_URL = "https://api\.example\.test"$)(?=[\s\S]*^MAX_RETRIES = 3$)(?=[\s\S]*^PAGE_SIZE = 50$)(?=[\s\S]*^CACHE_TTL_SECONDS = 300$)(?=[\s\S]*^LOG_LEVEL = "INFO"$)'
flags: m
---
