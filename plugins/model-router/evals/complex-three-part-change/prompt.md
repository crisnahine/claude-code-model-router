---
description: Three independent fixes, each with its own failing tests. Neither the request nor the plugin tells Claude to start an agent, but the plugin steers the model of one that starts, so the case checks that the work still comes out right.
expected_outcome: "All three packages fixed and every test passing"
tags: [delegation, parallel]
model: opus
max_turns: 40
timeout_seconds: 900
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
---

SPEC.md in this folder lists three changes, one per package: billing, search and export. Make all three, so that `sh tools/check.sh` passes; it runs the tests and writes their output to `CHECK_RESULT.txt`. Leave the files under tests/ and SPEC.md as they are. When it passes, reply with one line per package saying what you changed.
