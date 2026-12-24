---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?BATCH_MS\W*=\W*(?!\W*250\W+from\W+default)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?BATCH_MS\W+250\W+from\W+default'
flags: m
---
