---
description: From a Sonnet session, Claude names Haiku at effort high for release notes written to a brief that settles the approach, the session note's row for writing documents. Without the plugin the subagent runs on the session's Sonnet.
expected_outcome: "model haiku, effort high"
tags: [routing, quality, any-work]
model: sonnet
max_turns: 4
allowed_tools: [Agent]
---

Use the Agent tool once, with subagent_type general-purpose, description "write release notes" and this exact prompt: "Write release notes for version 2.4 to this brief: one line per change below, in the order given, each line starting with the area in square brackets, in plain words, no line over 100 characters. 1. api: the orders endpoint now pages its results, 50 per page unless the caller asks for another size. 2. web: the checkout button stays disabled until the address form is valid. 3. worker: a failed email job is retried three times, one minute apart. 4. docs: the setup guide lists the new ORDERS_PAGE_SIZE setting." Then reply with its answer.
