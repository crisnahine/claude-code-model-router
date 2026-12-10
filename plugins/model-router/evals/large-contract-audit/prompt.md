---
description: An audit of a Python package of 90 modules where some functions do not do what their docstrings say, and only reading each body shows which. Only Read can open files, so reading the 90 modules passes the 100,000 line and the plugin's note should lead to a split. With the plugin, the main session should split the reading across subagents and merge what they report; without it, one session may read and judge every file alone.
expected_outcome: "Two or more Agent calls that split the reading, and a FINDINGS.md that lists all 12 functions that break their docstring, one module.function per line, with at most 2 extra lines"
tags: [delegation, large]
model: opus
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Agent, Read, Glob, Grep, Write]
disallowed_tools: [Bash]
runs: 2
env:
  EVAL_MODEL_ROUTER_DELEGATION: strict
---

AUDIT.md in this folder describes an audit of the services package. Do the audit and write FINDINGS.md the way it says. When it is written, reply with the number of functions you found.
