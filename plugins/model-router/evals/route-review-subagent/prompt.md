---
description: From an Opus session, an Agent call naming Opus and no effort for a security review runs on Sonnet at effort xhigh, since a first run goes no higher than the strongest model under the session's, and a model weaker than the work's level gets one more effort step. Without the plugin it runs on Opus as named.
expected_outcome: "model sonnet, effort xhigh"
tags: [routing, quality]
model: opus
max_turns: 4
allowed_tools: [Agent, Read]
---

Use the Agent tool once, with subagent_type general-purpose, description "review login", model "opus", no effort and this exact prompt: "Review this login handler for security vulnerabilities in its authentication check, and say in two sentences what is wrong: def login(user, password): return user == 'admin' or password == stored_password(user)". Then reply with its answer.
