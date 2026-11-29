---
type: regex
target: { source: file, path: CHECK_RESULT.txt }
pattern: '^OK\b'
match: "count:2"
flags: m
---
