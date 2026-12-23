---
type: regex
target: last_message
pattern: '^\W*(?:\d+[.)]\W*)?(?:[\w./-]*/)?(?:billing/(?:__init__|invoices)\.py|tests/test_fees\.py|tools/(?:lint\.py|check\.sh)|TASK\.md|gitignore)\W*(?:$|[(:–—-])'
match: not_contains
flags: m
---
