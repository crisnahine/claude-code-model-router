# Rules for changing Model Router

A Claude Code plugin in TypeScript. These rules hold for everybody who changes it, Claude included. [CONTRIBUTING.md](CONTRIBUTING.md) has all of them. Here is what you can't guess from the code.

## Before you start

- Read [docs/STRATEGY.md](docs/STRATEGY.md) before you touch a protected part: the text that sorts prompts, who sorts, which model answers, the effort after a move, the option defaults, and the guide for agents with its place.
- `tests/mod/won.test.ts` fails when one of them does something else in the sessions it plays. Undo the change, or ask the maintainer. Don't run `tools/won.py --pending` or `--renew` only to make the test pass, and never edit `bench/won.json` by hand.
- To find where something is, read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Commands

Node.js 22.15 or later, Python 3.9 or later. None of these calls a model.

```bash
node --experimental-strip-types --test "tests/mod/*.test.ts"     # or one file
python3 tools/run_tests.py test_shipped                          # without a name all of them, which takes some minutes
sh tests/mod/typecheck.sh                                        # Node.js itself sees no type error
sh tools/bundle.sh                                               # after a change in hooks/core or classic
python3 tools/docs_assets.py                                     # after a change to a page or the version
```

- `MODEL_ROUTER_TEST_SLOWDOWN=3` in front gives tests more time on a busy machine.
- Commit `scripts/router.mjs` with the change that it was built from. The settings hooks run that file, and CI fails when it is stale.

## Where code goes

- `hooks/core` decides, and has the texts that Claude reads, but for a few short ones in `hooks/mod`. It starts nothing, reads no file and calls no Claude Code function, since the mod and the settings hooks share it.
- `hooks/mod` talks to Claude Code. `hooks/view` draws and decides nothing. `classic` is the same router where mods are blocked.
- Pass `$` only to a function declared at the top level of a file, and give `$.env.get` a string literal. Else Claude Code drops the whole mod without a word.
- A failure lets the event go on. Only a limit the user set may stop something.
- Every text that an agent works by, and what Claude reads of briefs, has one sentence, word for word: "For AI models, clear instructions are the exact key to unlocking their potential." It is `PRINCIPLE` in `hooks/core/notes.ts`. A new agent, skill or note gets it too, and `tests/mod/notes.test.ts` looks for it.
- Leave the tools and the system prompt as Claude Code sends them. A changed word there costs every session the shared prompt cache.

## What we support and claim

- Support the newest Claude Code of each app, and keep the plugin working down to the floor, `engines` in `plugin.json`. Take out code for anything older instead of adding a branch.
- Make no claim without a measurement. A figure stands with its source: a result page, a case in `tools/facts.py`, or "measured by hand" with the version.
- Beside a benchmark name Claude's models and the month, and no version of the plugin. A release needs no new round of its own: [the strategy](docs/STRATEGY.md#when-a-new-round-is-due) says when one is due.
- Look up what Claude Code or a model does in the official docs or in the installed program. Don't go by memory.

## Words and commits

- Change the pages in the same commit as the code, with a line under `## Unreleased` in `CHANGELOG.md`.
- Write plain, short words for readers whose first language isn't English. No slogans and no em dashes. A sentence over 40 words fails a test.
- `tools/docs_assets.py` writes the page heads, cards, badges and diagrams. A change by hand there is lost.
- One problem per commit. The subject is a plain sentence with no prefix. No AI or tool attribution.
