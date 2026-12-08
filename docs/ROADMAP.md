<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="TESTING.md">Testing</a> &nbsp;&middot;&nbsp; Next: <a href="../CHANGELOG.md">Changelog</a></p>
<!-- End of page head. -->

# Roadmap

What isn't done yet.

## Next

- Read a check in a command the shell refuses, such as a syntax error or a closed file descriptor, as no check. The Stop check counts it.
- Give two parts of the Stop check's reader tests of their own: the `_asked` helpers and the stamp compare in `gates.py`.
- Keep the table after three lost messages and a restart of the mod. That case still loses it.
- Stop a stray confirm, for a note the plugin never recorded, from costing one extra copy of the table.
- Tell the session's own shell changes apart from a background agent's. A file the session's own shell changes while a background agent's shell command runs counts as that agent's change, so the Stop check can ask about a change the session made itself.
- Hold a fork to your own effort level where a project sets `effortLevel`. The router leaves forks alone, so a fork runs at the project's level.
- See a model or effort variable set only in the shell once a project's settings set the same one.
- Make `bench/run.py` enforce a cap on runs per process.
- Route a call when the session's model is unknown and only `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is set. Such a call is kept and runs on the session's model, whatever that is.
- Split the docs' older sentences over 40 words. Many still run longer than that.
- In a Haiku session with your own `levels.standard` raised to a stronger model, the note's lead says "up to haiku", a call that names Sonnet is held to Haiku, and a call that names nothing runs on your level.
- A call that names Haiku at `high` is recorded at the lookup level in the ledger. Its route is as named.
- Under `CLAUDE_CODE_SUBAGENT_MODEL` without the force variable, the `implementer` agent runs on its own file's model and effort, as any agent with a model does.
- Three levers for delegated work have no measurement yet: Haiku at `medium` for standard work in cost-first setups (the cheapest in a small experiment, and slower than a session with no plugin), a cap on long stress-test loops inside agents, and Sonnet for the hard task classes only.
- Forks, in-process teammates and a session started with `--agent` are not driven end to end.
- Widen the per-call count once a round shows a one-line fix in a long file still stays inline. Each call counts at most 4,000 characters toward the 100,000 line, so a session that reads a large task in under 25 calls gets no delegation note.
- The router can't tell a level set only for the current turn (a skill's effort, `ultrathink`) from the session's level, so for a first-level agent with `CLAUDE_CODE_SUBAGENT_EFFORT` set it records the variable's level where Claude Code runs the agent at the turn's level.
- Read `task`, `mage`, `composer`, `lein`, `gleam`, `ng`, `dune` and `dbt test` as checks in the Stop check. They read as no check, and adding them breaks cases `tests/test_gates_wave.py` pins as no check, such as `task -d`, `composer validate` and `dbt test -- --fix`.
- Answer a call whose `model` is not a string. With no cap and no session model on record, such a call makes the `pre-agent` hook exit 1 with no answer. Claude Code rejects one for a subagent call before any hook, so only a workflow script can send it.
- Tell the user how to turn off the refusal when the first one fires, with a toast from the mod. The refusal's text goes to Claude, and naming the setting there changes what the model reads, which no round has measured.
- Quote `$ARGUMENTS` in the skills' shell lines. Text with an unbalanced quote, such as `last week's`, aborts `/model-router:usage`. Claude Code's permission check already refuses a redirect or a `;` in it.
- Rewrite the `found-the-bypass` grader of the `route-review-subagent` eval. Its `should use and` alternative passes a wrong reply ("should use and hash the password") and it rejects right ones such as "the password is never compared".
- Record a check as it runs, with a `PostToolUse` hook, so a check older than the last 1 MiB of the transcript still counts. The Stop check reads only that tail and asks again in 6 of 644 check turns measured.
- Start the hooks with a shell other than `sh`. Each hook and the mod run `sh`, which comes with Git for Windows, so a Windows machine without it gets no hooks, only the mod's hold on a model a call names.
- Keep the mod's per-agent state (recorded effort, calls in flight, notes) in `$.state`. It lives in variables inside `register`, so a reload of the module loses it.
- Assert reason codes in the tests in place of sentences. About 280 `assertIn` calls match 40 or more characters of text the plugin prints.

## Later

- Run it live on Amazon Bedrock, Vertex AI and Microsoft Foundry.
- Check the Desktop app's window and the VS Code panel by hand, and the other cases [TESTING.md](TESTING.md#the-interactive-features-by-hand) lists as not run by hand.
