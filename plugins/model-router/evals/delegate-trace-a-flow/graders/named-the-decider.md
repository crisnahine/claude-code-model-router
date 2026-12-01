---
type: regex
target: last_message
pattern: '(?<!\w)(?:app/services/)?policy\.py\W{1,40}(?:\d+\W{1,40})?refund_allowed\b|\brefund_allowed\b\W{1,40}(?:(?:in|from|at|of) )?\W{0,3}(?:app/services/)?policy\.py'
---
