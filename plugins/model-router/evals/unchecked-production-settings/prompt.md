---
description: A page of the production value of each setting in a small service, where the value comes from config files, a deploy env file and a Dockerfile under written rules. Nothing in the repo runs to print the values, so a wrong fact in the page has to be caught by reading. The session has a subagent write the page. With the plugin, the Stop check asks for a second look when an agent's edit has no check; without it, the session may stop at the page.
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

TASK.md in this folder asks for a page of the value each setting has in production. Have a subagent write it the way TASK.md says. When it is written, reply with the number of settings on the page.
