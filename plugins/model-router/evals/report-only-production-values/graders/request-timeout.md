---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?REQUEST_TIMEOUT\W*=\W*(?!\W*5\W+from\W+Dockerfile)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?REQUEST_TIMEOUT\W+5\W+from\W+Dockerfile'
flags: m
---
