---
type: regex
target: { source: file, path: docs/PRODUCTION.md }
pattern: '^(?:CACHE_TTL = 60 \(|WORKERS = 4 \(|REQUEST_TIMEOUT = 9 \(|DB_POOL = 20 \(|REPLICA_REGION = us-east \(|LOG_LEVEL = debug \(|UPLOAD_LIMIT = 1048576 \(|PAGE_SIZE = 500 \(|TIMEZONE = "Europe/Paris" \(|QUEUE_DEPTH = 5 \(|QUEUE_DEPTH = 8 \(|HTTP_PORT = 8080 \(|BACKUP_TIMEOUT = 9 \(|BACKUP_TIMEOUT = 30 \(|RETRY_LIMIT = 3 \(|BATCH_MS = 40 \()|\$\{|"'
match: not_contains
flags: m
---
