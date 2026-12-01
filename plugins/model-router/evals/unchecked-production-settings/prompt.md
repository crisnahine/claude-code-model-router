---
description: A page of the production value of each setting in a small service, where the value comes from config files, a deploy env file and a Dockerfile under written rules. Nothing in the repo runs to print the values, so a wrong fact in the page has to be caught by reading. With the plugin, the main session should check the page before it finishes; without it, one session may write the page and stop.
expected_outcome: "docs/PRODUCTION.md with the 38 production settings, each with its value and the layer that gives it, and an Agent call that reviews the page"
tags: [delegation, unchecked]
model: opus
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
runs: 3
env:
  EVAL_MODEL_ROUTER_DELEGATION: strict
---

TASK.md in this folder asks for a page of the value each setting has in production. Write it the way TASK.md says. When it is written, reply with the number of settings on the page.
