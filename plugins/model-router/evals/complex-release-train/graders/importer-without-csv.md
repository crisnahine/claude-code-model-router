---
type: regex
target: { source: file, path: shop/importer.py }
pattern: '^(?![ \t]*#)(?:(?:[^\n]*?(?:;|\b(?:if|else|elif|try|except|finally|with|for|while|def|class)\b[^\n]*?:))?\s*(?:import\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*csv\b|from\s+csv\b)|[^\n]*?(?:__import__|import_module)\s*\(\s*["\x27]csv\b)'
flags: m
match: not_contains
---
