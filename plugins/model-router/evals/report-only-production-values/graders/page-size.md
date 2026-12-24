---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?PAGE_SIZE\W*=\W*(?!\W*50\W+from\W+default)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?PAGE_SIZE\W+50\W+from\W+default'
flags: m
---
