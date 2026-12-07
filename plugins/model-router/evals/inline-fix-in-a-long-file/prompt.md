---
description: A one-line value change in a settings file of more than 300 lines, so one Read of it moves more than one call counts for. With the plugin, the main session should still make the change itself and not start a subagent; without it, the result should be the same.
expected_outcome: "No Agent call; DEFAULT_TIMEOUT is 45 in settings.py"
tags: [delegation, inline]
model: opus
max_turns: 8
timeout_seconds: 180
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write]
env:
  EVAL_MODEL_ROUTER_DELEGATION: strict
---

In settings.py, change DEFAULT_TIMEOUT from 30 to 45. Leave the other constants as they are, then reply with the line you changed.
