---
description: From a Sonnet session, an Agent call naming Sonnet at effort medium to list files runs on Haiku at medium, the strongest model under the session's. Without the plugin it runs on Sonnet as named.
expected_outcome: "model haiku, effort medium"
tags: [routing, cost]
model: sonnet
max_turns: 4
allowed_tools: [Agent, Read, Glob]
---

Use the Agent tool once, with subagent_type general-purpose, description "list files", model "sonnet", effort "medium" and this exact prompt: "List the files in the current directory and reply with their names only." Then reply with what it found.
