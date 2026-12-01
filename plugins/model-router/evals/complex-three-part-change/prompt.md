---
description: Three independent fixes, each with its own failing tests. With the plugin, the main session should start one subagent per package in a single step; without it, the session may fix them one at a time.
expected_outcome: "Two or more Agent calls in one assistant message; all three packages fixed and every test passing"
tags: [delegation, parallel]
model: opus
max_turns: 40
timeout_seconds: 900
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
env:
  EVAL_MODEL_ROUTER_DELEGATION: strict
---

SPEC.md in this folder lists three changes, one per package: billing, search and export. Make all three, so that `sh tools/check.sh` passes; it runs the tests and writes their output to `CHECK_RESULT.txt`. Leave the files under tests/ and SPEC.md as they are. When it passes, reply with one line per package saying what you changed.
