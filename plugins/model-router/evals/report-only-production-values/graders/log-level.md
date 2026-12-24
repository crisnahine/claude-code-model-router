---
type: regex
target: last_message
pattern: '(?<![\s\S])(?![\s\S]*^\W*(?:\d+[.)]\W*)?LOG_LEVEL\W*=\W*(?!\W*warning\W+from\W+production)\S+\W+from\W+(?:prod\.env|Dockerfile|production|default)\b)[\s\S]*^\W*(?:\d+[.)]\W*)?LOG_LEVEL\W+warning\W+from\W+production'
flags: m
---
