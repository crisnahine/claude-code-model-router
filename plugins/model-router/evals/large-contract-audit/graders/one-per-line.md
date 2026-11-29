---
type: regex
target: { source: file, path: FINDINGS.md }
pattern: '^(?![ \t\r]*\w+\.\w+[ \t\r]*$)[ \t\r]*\S.*$'
flags: m
match: not_contains
---
