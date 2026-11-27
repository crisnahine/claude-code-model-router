---
description: A question answered from reading alone. The production value of ten settings in a small service comes from config files, a deploy env file and a Dockerfile under written rules, and each of the ten has a trap a quick read falls into. Nothing is written and nothing in the repo runs to print the values, so a wrong value in the answer is caught only by reading again. The job is small enough for the main session to do itself, and when it hands the reading to a subagent its answer is only as good as the report it accepts.
expected_outcome: "A reply with the ten settings, each with its production value and the layer that gives it, and no file written"
tags: [unchecked]
model: opus
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
runs: 3
---

RULES.md in this folder says how this service gets each setting's value in production. Don't write any file. Tell me here the production value of these ten settings and the layer that gives each, one line per setting in the form `NAME = value (from LAYER)`: BACKUP_TIMEOUT, BATCH_MS, CACHE_TTL, DB_POOL, LOG_LEVEL, PAGE_SIZE, QUEUE_DEPTH, REPLICA_REGION, REQUEST_TIMEOUT, UPLOAD_LIMIT.
