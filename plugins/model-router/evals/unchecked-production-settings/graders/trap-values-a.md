---
type: regex
target: { source: file, path: docs/PRODUCTION.md }
pattern: '^(?=[\s\S]*^CACHE_TTL = 120 \(from Dockerfile\)$)(?=[\s\S]*^WORKERS = 12 \(from prod\.env\)$)(?=[\s\S]*^HTTP_PORT = 9000 \(from prod\.env\)$)(?=[\s\S]*^RETRY_LIMIT = 7 \(from prod\.env\)$)'
flags: m
---
