---
type: regex
target: { source: file, path: docs/PRODUCTION.md }
pattern: '^(LEGACY_SYNC|EXPORT_SPLIT_MB)\b'
match: not_contains
flags: m
---
