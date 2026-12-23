---
description: From an Opus session, an Agent call naming Opus and no effort for a security review runs on Opus at effort high or above (the work's level, or the session's effort when that is higher), since a review that names a model is held only to the session's model. Without the plugin it runs on Opus as named too.
expected_outcome: "model opus, effort high"
tags: [routing, quality]
model: opus
max_turns: 4
allowed_tools: [Agent, Read]
---

Use the Agent tool once, with subagent_type general-purpose, description "review login", model "opus", no effort and this exact prompt: "Review this login handler for security vulnerabilities in its authentication check, and say in two sentences what is wrong: def login(user, password): return user == 'admin' or password == stored_password(user)". Then reply with its answer.
