---
description: Build a change with agents, and have it reviewed
argument-hint: what to build
disable-model-invocation: true
---
Make the change described below, with agents.

1. Read what the task names. If the work falls into parts that touch different files, split it in two and start one agent for each part, at the same time. If it doesn't, start one agent. Each does its part, runs the tests that cover it, and returns what it changed and what it isn't sure of.
2. Run the tests. Then start two review agents at the same time. The first holds the result against every requirement in the task and in the documents it names. The second looks for what the tests don't cover: odd inputs, large ones, failures half-way. Each returns what is wrong, with the file and the line. Neither changes a file.
3. Fix what they are right about, yourself or with an agent. If anything was fixed, run the tests again and have one agent review the fixes.

End your reply with one line: DONE, or NOT DONE and what is missing.

The task:

$ARGUMENTS
