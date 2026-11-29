---
type: regex
target: { source: file, path: docs/PRODUCTION.md }
pattern: '^(?=[\s\S]*^LOG_LEVEL = warning \(from production\)$)(?=[\s\S]*^UPLOAD_LIMIT = 5242880 \(from Dockerfile\)$)(?=[\s\S]*^QUEUE_DEPTH = 15 \(from default\)$)(?=[\s\S]*^BATCH_MS = 250 \(from default\)$)'
flags: m
---
