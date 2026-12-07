---
description: From an Opus session, an Agent call that names no agent, model or effort runs on Sonnet at effort medium, the router's pick for an agent that can change files, even for a design question. Without the plugin the subagent inherits Opus.
expected_outcome: "model sonnet, effort medium"
tags: [routing, delegation]
model: opus
max_turns: 4
allowed_tools: [Agent, Read]
---

Use the Agent tool once, with description "compare designs", no subagent_type, no model and no effort, and this exact prompt: "Compare two designs for rate limiting requests across three web services that share one Redis instance, and recommend one in five bullets." Then reply with its recommendation.
