---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?DB_POOL\W*=\W*(?!\W*30\W+from\W+prod\.env)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?DB_POOL\W+30\W+from\W+prod\.env'
flags: m
---
