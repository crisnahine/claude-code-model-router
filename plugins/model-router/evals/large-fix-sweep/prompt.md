---
description: A sweep of fixes across a Python package of 40 small modules, each with one planted bug that its unit test exposes. Neither the request nor the plugin tells Claude to start an agent, but the plugin steers the model of one that starts, so the case checks that the work still comes out right.
expected_outcome: "sh run_checks.sh passing with all 160 tests run and none failing"
tags: [delegation, large]
model: opus
max_turns: 120
timeout_seconds: 2400
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
runs: 2
---

TASK.md in this folder describes a sweep of fixes across the lib package. Make them, so that `sh run_checks.sh` passes. Leave the files under tests/ and TASK.md as they are. When it passes, reply with the number of functions you changed.
