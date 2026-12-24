---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?CACHE_TTL\W*=\W*(?!\W*120\W+from\W+Dockerfile)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?CACHE_TTL\W+120\W+from\W+Dockerfile'
flags: m
---
