---
description: Three independent fixes, each with its own failing tests. The repository is far below the 200,000 line, so with the plugin the session is told nothing about delegating and works as it chooses; without it, the same. The case checks the work.
expected_outcome: "All three packages fixed and every test passing"
tags: [delegation, parallel]
model: opus
max_turns: 40
timeout_seconds: 900
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
env:
  EVAL_MODEL_ROUTER_DELEGATION: strict
---

SPEC.md in this folder lists three changes, one per package: billing, search and export. Make all three, so that `sh tools/check.sh` passes; it runs the tests and writes their output to `CHECK_RESULT.txt`. Leave the files under tests/ and SPEC.md as they are. When it passes, reply with one line per package saying what you changed.
