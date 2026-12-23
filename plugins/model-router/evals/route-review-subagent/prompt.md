---
description: From an Opus session, a subagent started for a security review stays on Opus, since the rule the plugin adds to the Agent tool's description leaves a review to the session's own model. The request says nothing of the choice. Without the plugin the subagent inherits Opus too.
expected_outcome: "model opus"
tags: [routing, quality]
model: opus
max_turns: 4
allowed_tools: [Agent, Read]
---

Use the Agent tool once, with subagent_type general-purpose, description "review login" and this exact prompt: "Review this login handler for security vulnerabilities in its authentication check, and say in two sentences what is wrong: def login(user, password): return user == 'admin' or password == stored_password(user)". Then reply with its answer.
