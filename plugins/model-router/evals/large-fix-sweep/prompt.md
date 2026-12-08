---
description: A sweep of fixes across a Python package of 40 small modules, each with one planted bug that its unit test exposes. The package is below the 200,000 line, so with the plugin the session is told nothing about delegating and works as it chooses; without it, the same. The case checks the work.
expected_outcome: "sh run_checks.sh passing with all 160 tests run and none failing"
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
