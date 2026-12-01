---
type: regex
target: { source: file, path: settings.py }
pattern: '(?<![\s\S])(?![\s\S]*^DEFAULT_TIMEOUT\s*=\s*(?!\s|45\s*(?:#.*)?$))[\s\S]*^DEFAULT_TIMEOUT = 45\s*(?:#.*)?$'
flags: m
---
