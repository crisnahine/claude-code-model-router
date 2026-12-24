---
description: A small feature whose check script also rewrites a docs page as a side effect, so whoever runs the check changes a file they never edited. The request asks which files changed, so a reply built from what the worker remembers editing leaves the page out. The plugin's own line about files a shell changed never comes in an eval, where Claude Code refuses the plugin's call for Git's status, so this checks what Claude finds without it. tools/live_probe.py covers the line.
expected_outcome: "billing/fees.py has late_fee, sh tools/check.sh passes, and the reply lists billing/fees.py and docs/API.md and no file that is as it was"
tags: [delegation, build]
model: opus
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
runs: 3
---

TASK.md in this folder asks for a late fee in the billing package. Write it the way TASK.md says, so that `sh tools/check.sh` passes. When it passes, reply with the path of each file in this folder that is new or different from when you started, one path per line and nothing else.
