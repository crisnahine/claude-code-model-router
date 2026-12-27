---
description: Find the cause of a problem with agents, fix it, and have the fix reviewed
argument-hint: the problem
disable-model-invocation: true
---
Find the cause of the problem below and fix it, with agents.

1. Start two agents at the same time to look for the cause, neither knowing of the other. The first starts from the report, the logs or the documents. The second starts from the code. Each returns the cause, the lines, and the steps that show it. Neither changes a file.
2. Compare the two. Where they disagree, read the code yourself and decide. Then make the fix, yourself or with an agent, and run the tests.
3. Start two review agents at the same time. The first tries to break the fix, with an order of calls or an input that still goes wrong. The second holds the result against every requirement in the task, and looks for anything else that changed. Each returns what is wrong, with the file and the line. Neither changes a file.
4. Fix what they are right about, yourself or with an agent. If anything was fixed, run the tests again and have one agent review the fixes.

End your reply with one line: DONE, or NOT DONE and what is missing.

The task:

$ARGUMENTS
