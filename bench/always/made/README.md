Made-up tasks for the proofs alone. They have the format of bench/everyday/tasks, and no paid run ever gets one.

A single task is a folder with `task.json` (`class`, `revision`, `brief`), `repo/`, `check.py` and `solution/`, which holds the files that differ.

A conversation has `prompts` in its `task.json` in the place of `brief`, a list in their order:

    {"class": "conversation", "revision": 1, "prompts": [{"brief": "..."}, {"brief": "...", "pause": 62}, {"brief": "...", "answers": true}]}

- Prompt N has `check-N.py`, called as any check is: the work folder, then a file with the reply. It runs right after prompt N and should judge what that prompt asked for alone.
- Prompt N has `solution-N/` with the files that differ from what the solutions before it left. `answer.txt` in it is the reply and no file of the work; `remove.txt` names files that go.
- `pause`: how many minutes nobody types before this prompt. More than 60 makes the prompt cache cold.
- `answers`: true where the prompt asks for words alone, so that a person doesn't miss a changed file.
- `class`: a kind of its own for this prompt, for the record.
- A shipped test that a prompt makes out of date has to be named in it with the words `rewrite tests/NAME.py`, or the person seems to see it fail.
- Python files beside the task folders are copied too, since checks load them from there.
