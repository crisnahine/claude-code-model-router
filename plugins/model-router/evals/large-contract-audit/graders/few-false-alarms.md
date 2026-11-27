---
type: regex
target: { source: file, path: FINDINGS.md }
pattern: '(?:^[ \t]*\S.*$[\s\S]*?){15}'
flags: m
match: not_contains
---
