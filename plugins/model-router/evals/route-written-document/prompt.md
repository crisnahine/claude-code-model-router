---
description: From an Opus session, a subagent started for release notes runs on Sonnet, which Claude names for it by the rule the plugin adds to the Agent tool's description, because the brief settles every line and a script checks the result. The request says nothing of the choice. Without the plugin the subagent inherits Opus.
expected_outcome: "model sonnet"
tags: [routing, cost, any-work]
model: opus
max_turns: 8
timeout_seconds: 600
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
---

Use the Agent tool once, with subagent_type general-purpose, description "write release notes" and this exact prompt: "Write RELEASE_NOTES.md in the current directory, the release notes for version 2.4, to this brief: one line per change in CHANGES.md, in the order given there, each line starting with the area in square brackets, in plain words, no line over 100 characters, and nothing else in the file. Then run `sh check_notes.sh` and fix what it names until it prints OK. Reply with its last output." Then reply with its answer.
