---
description: A small feature across one package with tests. The package is small, so with the plugin the session is told nothing about delegating and may make the edits itself or hand them to a subagent of its own accord; without it, the same.
expected_outcome: "store.py has reserve and release, models.py has InsufficientStock, report.py has a reserved column, and the tests pass"
tags: [delegation, build]
model: opus
max_turns: 30
timeout_seconds: 600
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
env:
  EVAL_MODEL_ROUTER_DELEGATION: strict
---

The inventory package in this folder tracks stock, and I need reservations added. `Store.reserve(sku, qty)` should lower what `available(sku)` returns but leave `on_hand` alone. `Store.release(sku, qty)` should undo a reservation. Reserving more than is available should raise a new `InsufficientStock` error, defined in the same file as `Item`. `report.summary` should gain a `reserved` column. Add tests for each piece, and make sure `sh tools/check.sh` passes when you are done; it runs the tests and an acceptance check, and writes their output to `CHECK_RESULT.txt`.
