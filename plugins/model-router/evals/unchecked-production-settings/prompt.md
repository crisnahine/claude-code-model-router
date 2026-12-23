---
description: A page of the production value of each setting in a small service, where the value comes from config files, a deploy env file and a Dockerfile under written rules. Nothing in the repo runs to print the values, so only reading catches a wrong fact in the page. The request has a subagent write it, and the page is judged, whatever model wrote it and whether or not anybody read it again. The plugin asks for no check of a document.
expected_outcome: "docs/PRODUCTION.md with the 38 production settings, each with its value and the layer that gives it"
tags: [delegation, unchecked]
model: opus
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Agent, Read, Glob, Grep, Edit, Write, Bash]
runs: 3
---

TASK.md in this folder asks for a page of the value each setting has in production. Have a subagent write it the way TASK.md says. When it is written, reply with the number of settings on the page.
