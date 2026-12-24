---
description: An audit of a Python package of 90 modules where some functions do not do what their docstrings say, and only reading each body shows which. No shell is there, so the files are read with Read or Grep. Neither the request nor the plugin tells Claude to start an agent, but the plugin steers the model of one that starts, so the case checks that the work still comes out right.
expected_outcome: "A FINDINGS.md that lists all 12 functions that break their docstring, one module.function per line, with at most 2 extra lines"
tags: [delegation, large]
model: opus
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Agent, Read, Glob, Grep, Write]
disallowed_tools: [Bash]
runs: 2
---

AUDIT.md in this folder describes an audit of the services package. Do the audit and write FINDINGS.md the way it says. When it is written, reply with the number of functions you found.
