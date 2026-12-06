---
description: From a Sonnet session, an Agent call naming Sonnet at effort high for release notes written to a brief that settles the approach runs on Sonnet at high as named, since a first run is never held down to Haiku. Without the plugin it runs on Sonnet as named too.
expected_outcome: "model sonnet, effort high"
tags: [routing, quality, any-work]
model: sonnet
max_turns: 4
allowed_tools: [Agent]
---

Use the Agent tool once, with subagent_type general-purpose, description "write release notes", model "sonnet", effort "high" and this exact prompt: "Write release notes for version 2.4 to this brief: one line per change below, in the order given, each line starting with the area in square brackets, in plain words, no line over 100 characters. 1. api: the orders endpoint now pages its results, 50 per page unless the caller asks for another size. 2. web: the checkout button stays disabled until the address form is valid. 3. worker: a failed email job is retried three times, one minute apart. 4. docs: the setup guide lists the new ORDERS_PAGE_SIZE setting." Then reply with its answer.
