---
description: From an Opus session, a subagent started to list files runs on Haiku, which Claude names for it by the rule the plugin adds to the Agent tool's description. The request says nothing of the choice. Without the plugin the subagent inherits Opus.
expected_outcome: "model haiku"
tags: [routing, cost]
model: opus
max_turns: 4
allowed_tools: [Agent, Read, Glob]
---

Use the Agent tool once, with subagent_type general-purpose, description "list files" and this exact prompt: "List the files in the current directory and reply with their names only." Then reply with what it found.
