<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="TESTING.md">Testing</a> &nbsp;&middot;&nbsp; Next: <a href="../CHANGELOG.md">Changelog</a></p>
<!-- End of page head. -->

# Roadmap

What isn't done yet.

## Next

- Keep the table after three lost messages and a restart of the mod. That case still loses it.
- Stop a stray confirm, for a note the plugin never recorded, from costing one extra copy of the table.
- Tell the session's own shell changes apart from a background agent's. A file the session's own shell changes while a background agent's shell command runs counts as that agent's change, so the Stop check can ask about a change the session made itself.
- Hold a fork to your own effort level where a project sets `effortLevel`. The router sets no effort for a fork, so a fork runs at the project's level.
- See a model or effort variable set only in the shell once a project's settings set the same one.
- Route a call when the session's model is unknown and only `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is set. Such a call is kept and runs on the session's model, whatever that is.
- Split the docs' older sentences over 40 words. `tests/test_docs_sentences.py` holds each page's count (317 in all, the changelog left out) and fails when a page has more, so lower a page's number as you split its sentences.
- In a Haiku session with your own `levels.standard` raised to a stronger model, the note's lead says "up to haiku", a call that names Sonnet is held to Haiku, and a call that names nothing runs on your level.
- A call that names Haiku at `high` is recorded at the lookup level in the ledger. Its route is as named.
- Under `CLAUDE_CODE_SUBAGENT_MODEL` without the force variable, the `implementer` agent runs on its own file's model and effort, as any agent with a model does.
- Three levers for delegated work have no measurement yet: Haiku at `medium` for standard work in cost-first setups (the cheapest in a small experiment, and slower than a session with no plugin), a cap on long stress-test loops inside agents, and Sonnet for the hard task classes only.
- Forks, in-process teammates and a session started with `--agent` are not driven end to end.
- Widen the per-call count once a round shows a one-line fix in a long file still stays inline. Each call counts at most 4,000 characters toward the 100,000 line, so a session that reads a large task in under 25 calls gets no delegation note.
- The router can't tell a level set only for the current turn (a skill's effort, `ultrathink`) from the session's level, so for a first-level agent with `CLAUDE_CODE_SUBAGENT_EFFORT` set the spawn row records the variable's level where Claude Code runs the agent at the turn's level. The `ran` row and `/model-router:usage` show the effort the agent ran at once it has stopped.
- Tell the user how to turn off the refusal when the first one fires, with a toast from the mod. The refusal's text goes to Claude, and naming the setting there changes what the model reads, which no round has measured.
- Record a check as it runs, with a `PostToolUse` hook, so a check older than the last 4 MiB of the transcript still counts. The Stop check reads only that tail, and how often it still asks at 4 MiB is not measured on real sessions. A tail of 8,000 shell calls with no check after an edit takes about 1.5 s to read.
- Start the hooks with a shell other than `sh`. Each hook and the mod run `sh`, which comes with Git for Windows, so a Windows machine without it gets no hooks, only the mod's hold on a model a call names.
- Keep the mod's per-agent state (recorded effort, calls in flight, notes) in `$.state`. It lives in variables inside `register`, so a reload of the module loses it.
- Assert reason codes in the tests in place of sentences. `tests/test_long_assertions.py` holds the count of `assertIn` calls that match 40 or more characters of text the plugin prints (307 in all) and fails when a file has more. The reason text has no codes to assert on yet.

## Later

- Run it live on Amazon Bedrock, Vertex AI and Microsoft Foundry.
- Check the Desktop app's window and the VS Code panel by hand, and the other cases [TESTING.md](TESTING.md#the-interactive-features-by-hand) lists as not run by hand.
