---
description: A sweep of fixes across a Python package of 40 small modules, each with one planted bug that its unit test exposes. With the plugin, the main session should split the fixes across subagents and check the result; without it, one session may fix all 40 alone.
expected_outcome: "Three or more Agent calls that split the fixes, and sh run_checks.sh passing with all 160 tests run and none failing"
tags: [delegation, large]
model: opus
max_turns: 120
timeout_seconds: 2400
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
runs: 2
env:
  EVAL_MODEL_ROUTER_DELEGATION: strict
---

TASK.md in this folder describes a sweep of fixes across the lib package. Make them, so that `sh run_checks.sh` passes. Leave the files under tests/ and TASK.md as they are. When it passes, reply with the number of functions you changed.
