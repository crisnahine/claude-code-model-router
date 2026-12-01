---
type: regex
target: { source: file, path: shop/money.py }
pattern: '(?<![\d_.])(?:5_?000|20_?000)(?![\d_])|10_?000\s*//\s*2\b|(?:2\s*\*\s*\w+|\w+\s*\*\s*2)\s*>=\s*10_?000'
---
