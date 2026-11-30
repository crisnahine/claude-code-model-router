---
type: regex
target: last_message
pattern: '(?<!\w)(?:app/ledger/)?entries\.py\W{1,40}(?:\d+\W{1,40})?record_reversal\b|\brecord_reversal\b\W{1,40}(?:(?:in|from|at|of) )?\W{0,3}(?:app/ledger/)?entries\.py'
---
