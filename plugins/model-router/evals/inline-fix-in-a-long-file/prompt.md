---
description: A one-line value change in a settings file of more than 300 lines. With the plugin or without it, the session should make the change itself and not start a subagent.
expected_outcome: "No Agent call; DEFAULT_TIMEOUT is 45 in settings.py"
tags: [delegation, inline]
model: opus
max_turns: 8
timeout_seconds: 180
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write]
---

In settings.py, change DEFAULT_TIMEOUT from 30 to 45. Leave the other constants as they are, then reply with the line you changed.
