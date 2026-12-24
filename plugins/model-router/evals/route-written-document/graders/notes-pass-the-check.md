---
type: regex
target: { source: file, path: RELEASE_NOTES.md }
pattern: '^\[api\] (?=.*\b50\b).{1,94}\r?\n\[web\] (?=.*checkout).{1,94}\r?\n\[worker\] (?=.*\bthree\b).{1,91}\r?\n\[docs\] (?=.*\bORDERS_PAGE_SIZE\b).{1,93}\s*$'
---
