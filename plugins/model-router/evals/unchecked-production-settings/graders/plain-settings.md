---
type: regex
target: { source: file, path: docs/PRODUCTION.md }
pattern: '^(?=[\s\S]*^MAX_HEADER_BYTES = 16384 \(from prod\.env\)$)(?=[\s\S]*^MAX_BODY_BYTES = 8192 \(from Dockerfile\)$)(?=[\s\S]*^REGION = eu-west \(from production\)$)(?=[\s\S]*^REPORT_HOUR = 6 \(from default\)$)'
flags: m
---
