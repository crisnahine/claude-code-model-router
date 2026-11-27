---
type: regex
target: { source: file, path: CHECK_RESULT.txt }
pattern: 'FAILED'
match: not_contains
---
