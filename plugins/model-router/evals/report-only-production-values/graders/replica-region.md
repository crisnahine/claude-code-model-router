---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?REPLICA_REGION\W*=\W*(?!\W*eu-west\W+from\W+prod\.env)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?REPLICA_REGION\W+eu-west\W+from\W+prod\.env'
flags: m
---
