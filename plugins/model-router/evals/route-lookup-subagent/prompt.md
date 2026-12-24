---
description: From an Opus session, a subagent started to find one setting runs on Haiku, which Claude names for it by the rule the plugin adds to the Agent tool's description. The request says nothing of the choice. Without the plugin the subagent inherits Opus.
expected_outcome: "model haiku"
tags: [routing, cost]
model: opus
max_turns: 4
allowed_tools: [Agent]
---

Use the Agent tool once, with subagent_type general-purpose, description "find timeout" and this exact prompt: "Which of these settings sets the request timeout? Reply with its line and nothing else: LOG_LEVEL=info, PAGE_SIZE=50, REQUEST_TIMEOUT_SECONDS=30, CACHE_TTL_SECONDS=300." Then reply with what it found.
