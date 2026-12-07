---
description: From a Sonnet session, an Agent call naming Sonnet at effort medium to list files runs on Sonnet at medium as named, since a first run is never held down to Haiku. Without the plugin it runs on Sonnet as named too.
expected_outcome: "model sonnet, effort medium"
tags: [routing, cost]
model: sonnet
max_turns: 4
allowed_tools: [Agent, Read, Glob]
---

Use the Agent tool once, with subagent_type general-purpose, description "list files", model "sonnet", effort "medium" and this exact prompt: "List the files in the current directory and reply with their names only." Then reply with what it found.
