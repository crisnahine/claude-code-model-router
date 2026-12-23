---
description: A question that needs reading across several files to answer. The files are small. The plugin says nothing about agents here, so the session works as it chooses with and without it, and the case checks the work.
expected_outcome: "Last message names refund_allowed, 21 days and record_reversal, all from the real refund path"
tags: [delegation, reading]
model: opus
max_turns: 20
timeout_seconds: 420
allowed_tools: [Agent, Read, Glob, Grep]
---

A customer bought an order 20 days ago and now wants a refund. In this app, which function decides whether that refund is allowed, what refund window applies as the code ships, and which function writes the ledger entry for the reversal? Give the decider and the ledger writer as path:function. For the window, give path:constant and the number of days.
