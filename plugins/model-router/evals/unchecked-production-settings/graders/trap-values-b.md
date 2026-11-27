---
type: regex
target: { source: file, path: docs/PRODUCTION.md }
pattern: '^(?=[\s\S]*^REQUEST_TIMEOUT = 5 \(from Dockerfile\)$)(?=[\s\S]*^DB_POOL = 30 \(from prod\.env\)$)(?=[\s\S]*^BACKUP_TIMEOUT = 5 \(from prod\.env\)$)'
flags: m
---
