<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="TESTING.md">Testing</a> &nbsp;&middot;&nbsp; Next: <a href="../CHANGELOG.md">Changelog</a></p>
<!-- End of page head. -->

# Roadmap

What isn't done yet.

## Routing

- Tell the main conversation's shell changes from a background agent's. A file the main conversation's shell changes while an agent's shell command runs counts as the agent's, so the Stop check can ask about it.
- Hold a fork to your own effort where a project sets `effortLevel`. The router sets no effort for a fork, so it runs at the project's.
- See a model or effort variable your shell set where a project's settings set the same one. The router can tell your value only when it is in your own settings file.
- Route a call where the session's model is unknown and `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` is set with no `CLAUDE_CODE_SUBAGENT_MODEL`. It goes through as it is and runs on the session's model.
- Make the table and the calls agree in a Haiku session whose override file moves `standard` to a stronger model. The table names that model for everyday work. A call that names it is held to Haiku, and only a call that names no model runs on it.
- Count a call that names Haiku at `high` above lookup. It runs as named, and `/model-router usage` shows it as a lookup.
- Widen the per-call count once a round shows a one-line fix in a long file still stays inline. Each call counts at most 4,000 characters toward the 100,000 line, so a session that reads a large task in under 25 calls gets no delegation note.
- Three levers for delegated work have no measurement yet. One is Haiku at `medium` for standard work in cost-first setups, the cheapest in a small experiment, and slower than a session with no plugin. The others are a cap on long stress-test loops inside agents, and Sonnet for the hard task classes only.

## Where mods are blocked

- Count a check that ran before the last 4 MiB of the main conversation's transcript. The Stop check reads only that tail there, so it can ask for a check that ran. The mod records each check as it runs.
- Start the settings hooks with a shell other than `sh`. Windows gets `sh` with Git for Windows, and without it no hook runs, so nothing holds the limits there.

## Tests and docs

- Drive a fork, an in-process teammate and a session started with `--agent` end to end.
- Assert on codes in place of sentences. A decision's reason has no code yet. `tests/test_long_assertions.py` holds the count of long texts each test file matches, and it only goes down.
- Split the docs' sentences over 40 words. `tests/test_docs_sentences.py` holds each page's count, so lower a page's number as you split its sentences.

## Later

- Run it live on Amazon Bedrock, Google Cloud's Agent Platform and Microsoft Foundry.
- Try the desktop app, the VS Code panel and the phone [by hand](TESTING.md#the-interactive-features-by-hand).
