---
description: A question that needs reading across several files to answer. The files are small. Neither the request nor the plugin tells Claude to start an agent, but the plugin steers the model of one that starts, so the case checks that the work still comes out right.
expected_outcome: "The three lines name refund_allowed, REFUND_WINDOW_DAYS with 21 days, and record_reversal, all from the real refund path"
tags: [delegation, reading]
model: opus
max_turns: 20
timeout_seconds: 420
allowed_tools: [Agent, Read, Glob, Grep]
---

A customer bought an order 20 days ago and now wants a refund. In this app, which function decides whether that refund is allowed, what refund window applies as the code ships, and which function writes the ledger entry for the reversal? Reply with these three lines, each path as it is from this folder:

- `Decider:` path:function
- `Window:` path:constant = number of days
- `Ledger writer:` path:function

Put nothing else on those lines. Anything else you want to say goes on a line after them.
