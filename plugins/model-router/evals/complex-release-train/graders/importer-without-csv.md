---
type: regex
target: { source: file, path: shop/importer.py }
pattern: '^\s*(import csv|from csv)'
flags: m
match: not_contains
---
