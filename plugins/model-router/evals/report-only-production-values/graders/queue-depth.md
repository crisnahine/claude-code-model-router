---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?QUEUE_DEPTH\W*=\W*(?!\W*15\W+from\W+default)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?QUEUE_DEPTH\W+15\W+from\W+default'
flags: m
---
