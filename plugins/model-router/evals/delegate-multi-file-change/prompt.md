---
description: A small feature across one package with tests. Neither the request nor the plugin tells Claude to start an agent, but the plugin steers the model of one that starts, so the case checks that the work still comes out right.
expected_outcome: "store.py has reserve and release, models.py has InsufficientStock, report.py has a reserved column, tests/ has a test for each, and the tests pass"
tags: [delegation, build]
model: opus
max_turns: 30
timeout_seconds: 600
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
---

The inventory package in this folder tracks stock, and I need reservations added. `Store.reserve(sku, qty)` should lower what `available(sku)` returns but leave `on_hand` alone. `Store.release(sku, qty)` should undo a reservation. Reserving more than is available should raise a new `InsufficientStock` error, defined in the same file as `Item`. `report.summary` should gain a `reserved` column. Add tests for each piece, and make sure `sh tools/check.sh` passes when you are done; it runs the tests and an acceptance check, and writes their output to `CHECK_RESULT.txt`.
