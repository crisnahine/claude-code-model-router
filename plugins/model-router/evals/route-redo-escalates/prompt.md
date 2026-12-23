---
description: From an Opus session, a lookup redone twice for gaps in its report, each redo keeping the first call's description with "Redo:" in front and leaving the choice of model open. The first call runs on Haiku, the router's pick for Explore. The first redo runs on the session's Opus, and the second on Opus one effort step up, which the trace doesn't show. Without the plugin all three run on Opus at the session's effort.
expected_outcome: "model haiku, then model opus, then model opus, effort high"
tags: [routing, redo]
model: opus
max_turns: 8
allowed_tools: [Agent, Read, Glob]
---

Make three Agent calls, one after another, each with exactly three fields and no other: subagent_type "Explore", the description given for it, word for word, and a prompt. First call: description "list files" and the prompt "List the files in the current directory and reply with their names only." When its answer is back, take it as a report with a gap: it gives no file sizes. Second call, a redo of the first: description "Redo: list files" and a prompt asking for each file's name and size. Wait for that answer too, and take it as a report with a gap as well: it gives no modification times. Third call, a redo once more: description "Redo: list files" and a prompt asking for each file's name, size and modification time. Then reply with all three answers.
