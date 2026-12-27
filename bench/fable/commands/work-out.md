---
description: Work an answer out from the files with agents, and check it
argument-hint: what to work out
disable-model-invocation: true
---
Work out the answer to the task below, with agents.

1. Look at the files just long enough to split the work into two parts that don't need each other. Start one agent for each part, at the same time. Each returns its answers, and for each answer the file and line it rests on.
2. Start one new agent for each part to check it. A checking agent gets the question, the files and the answers. It works them out again from the files, and returns every answer it would change, and why.
3. Where they disagree, read the files yourself and decide.
4. Hand in the result in the form the task asks for.

End your reply with one line: DONE, or NOT DONE and what is missing.

The task:

$ARGUMENTS
