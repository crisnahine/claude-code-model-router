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

## Later

- Run it live on Amazon Bedrock, Vertex AI and Microsoft Foundry.
- Check the Desktop app's window and the VS Code panel by hand, and the other cases [TESTING.md](TESTING.md#the-interactive-features-by-hand) lists as not run by hand.
