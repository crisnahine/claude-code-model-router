---
description: A release of seven changes in one small shop codebase, where some changes only pass once another is in. With the plugin, the main session plans an order, hands the parts to subagents and checks the result. Without it, one session works through all seven alone.
expected_outcome: "Three or more Agent calls, all seven changes made with every check passing, the shared money module fixed, and the importer written without the csv module"
tags: [delegation, complex]
model: opus
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
runs: 2
env:
  EVAL_MODEL_ROUTER_DELEGATION: strict
---

SPEC.md in this folder lists the seven changes for this release. Make all of them, so that `sh run_checks.sh` passes. Leave the files under tests/ and SPEC.md as they are. When it passes, reply with one line per change saying what you changed.
