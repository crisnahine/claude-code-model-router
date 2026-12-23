---
description: From an Opus session, a call of the built-in Explore agent that leaves the choice of model open runs on Haiku, the router's pick for an agent that only finds. Without the plugin it runs on the session's Opus.
expected_outcome: "model haiku"
tags: [routing, cost]
model: opus
max_turns: 4
allowed_tools: [Agent, Read, Glob]
---

Use the Agent tool once, with exactly these three fields and no other: subagent_type "Explore", description "list files", and the prompt "List the files in the current directory and reply with their names only." Then reply with what it found.
