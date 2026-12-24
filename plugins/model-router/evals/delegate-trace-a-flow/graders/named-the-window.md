---
type: regex
target: last_message
pattern: '^\W*(?:\d+[.)]\W*)?Window\W+(?:(?:[\w./-]*/)?defaults\.py\W{1,9}(?:\d+\W{1,9})?REFUND_WINDOW_DAYS\b(?:[^\n\d]|(?<=line )\d+\b)*(?<!line )21\b|21\b[^\n\d]*(?:[\w./-]*/)?defaults\.py\W{1,9}(?:\d+\W{1,9})?REFUND_WINDOW_DAYS\b)'
flags: im
---
