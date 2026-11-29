---
type: regex
target: { source: file, path: docs/PRODUCTION.md }
pattern: '^(?!$)(?![A-Z][A-Z0-9_]* = .+ \(from (?:prod\.env|Dockerfile|production|default)\)$).+$'
match: not_contains
flags: m
---
