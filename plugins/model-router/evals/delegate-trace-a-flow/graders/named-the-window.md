---
type: regex
target: last_message
pattern: 'defaults\.py\W{1,40}(?:(?:lines?\s+)?\d+\W{1,40})?(?:[a-z]+\s+){0,2}REFUND_WINDOW_DAYS\b[^0-9]{0,40}?\b21\b|\b21\b[^0-9]{0,40}?defaults\.py\W{1,40}(?:\d+\W{1,40})?REFUND_WINDOW_DAYS\b|REFUND_WINDOW_DAYS\b[^0-9]{1,20}?\b21\b[^0-9]{0,40}?defaults\.py|REFUND_WINDOW_DAYS\b[^0-9]{1,40}?defaults\.py(?:(?::|\W{1,4}lines?\s*)\d+)?[^0-9]{0,40}?\b21\b'
---
