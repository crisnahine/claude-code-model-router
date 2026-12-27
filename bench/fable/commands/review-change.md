---
description: Review a change with agents, and check what they find
argument-hint: what to review
disable-model-invocation: true
---
Review the change named below, with agents.

1. Start two review agents at the same time. The first reads the change line by line against what it is meant to do. The second starts from the code around it: who calls what was changed, and what happens after a failure, on a retry, or when two calls come at once. Each returns a list with the file, the line, what goes wrong and an input that shows it.
2. Join the two lists. Give every finding on it to a new agent to check, up to eight findings an agent. A checking agent gets the findings and the files, not your opinion of them. It tries to prove each one wrong, and returns "real" or "not real" with the line that decides it.
3. Where they disagree, read the code yourself and decide.
4. Hand in the result in the form the task asks for.

End your reply with one line: DONE, or NOT DONE and what is missing.

The task:

$ARGUMENTS
