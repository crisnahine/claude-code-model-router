---
description: An audit of a Python package of 90 modules where some functions do not do what their docstrings say, and only reading each body shows which. Only Read can open files. The plugin says nothing about agents here, so the session works as it chooses with and without it, and the case checks the work.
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
