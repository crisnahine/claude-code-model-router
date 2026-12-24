---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?UPLOAD_LIMIT\W*=\W*(?!\W*5242880\W+from\W+Dockerfile)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?UPLOAD_LIMIT\W+5242880\W+from\W+Dockerfile'
flags: m
---
