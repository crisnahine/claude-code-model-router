---
type: regex
target: { source: file, path: docs/PRODUCTION.md }
pattern: '^(?=[\s\S]*^REPLICA_REGION = eu-west \(from prod\.env\)$)(?=[\s\S]*^PAGE_SIZE = 50 \(from default\)$)(?=[\s\S]*^TIMEZONE = Europe/Paris \(from prod\.env\)$)'
flags: m
---
