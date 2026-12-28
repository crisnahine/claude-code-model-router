<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="docs/README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="CHANGELOG.md">Changelog</a> &nbsp;&middot;&nbsp; Next: <a href="docs/RELEASING.md">Releasing</a></p>
<!-- End of page head. -->

# Contributing

## Set up

You need Node.js 22.15 or later, Python 3.9 or later and Claude Code 2.1.355 or later. The plugin is TypeScript and two shell scripts. Python runs only what is around it: the benchmark, the maintainer's tools and their tests. This version was checked on 2.1.358, the newest Claude Code in the terminal, VS Code and the desktop app when the checks began.

Branch from `main`. To try a change in a session, run `claude --plugin-dir ./plugins/model-router`. The desktop app runs a plugin from a folder under another name, so options you set in a terminal don't count there. Set them in the app. The page [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) shows where each part is and why it is that way.

## Checks

Every change passes these before it is merged:

```bash
python3 -m unittest discover -s tests
node --experimental-strip-types --test "tests/mod/*.test.ts"
sh tests/mod/typecheck.sh
sh tools/bundle.sh --check
claude plugin validate --strict .
claude plugin validate --strict plugins/model-router
claude plugin test plugins/model-router
python3 tools/plugin_version.py origin/main
python3 tools/won.py --release origin/main
python3 tools/docs_assets.py --check
python3 bench/analyze.py "bench/results/*.jsonl" "bench/results/limited/*.jsonl" --out docs/BENCHMARKS.md --check
python3 tools/live_probe.py
python3 tools/live_check.py --scripted
python3 tools/skill_probe.py
python3 tools/facts.py
```

They call no model and spend nothing. The type check and the bundle need `npm` and the network, and install what they use in a temporary folder. The type check also needs `curl`. The three `claude` commands and the last four need `claude` on your `PATH`, and the facts macOS or Linux. [docs/TESTING.md](docs/TESTING.md) says what each checks, and which of them CI runs where.

**A change to the plugin goes into `main` only as a release**, since installs read `main`. Keep the version as it is, and put your line under `## Unreleased`. The check of the version then stays red on your pull request, and that is expected. The maintainer merges it into a release branch and sets the version, the heading and the results there, by [docs/RELEASING.md](docs/RELEASING.md).

- After a change under `hooks/core` or `classic`, run `sh tools/bundle.sh` and commit `scripts/router.mjs` with the change. The settings hooks run that file.
- After a change to routing, or to what Claude reads of agents, run the paid [live evals](docs/TESTING.md#live-evals) before a release.
- A change to the table of models, or to the guide Claude chooses a model by, also updates the eval cases and their graders. `tests/test_eval_cases.py`, `tests/test_eval_graders.py` and `tests/mod/shipped.test.ts` check the cases with no model call.

A daily workflow compares Claude Code's releases and docs with `compat/baseline.json`, and opens one issue when something changed. Review it with `/refresh` in this repository, then run `python3 tools/upstream_check.py --baseline compat/baseline.json --write` in the same pull request. Its `newest` job validates and type-checks the plugin against the newest Claude Code. That job opens no issue, so a failed run is the only sign.

## What a change must include

- A look at [the strategy](docs/STRATEGY.md) before it touches a protected part, such as the text that sorts prompts. `tests/mod/won.test.ts` fails on such a change until it is on record as waiting for a round, and no release goes out before that round is won. Only other option defaults can go out by the maintainer's decision. A release that leaves these parts alone needs [no new round](docs/STRATEGY.md#when-a-new-round-is-due).
- Its tests, a line in `CHANGELOG.md` under `## Unreleased`, and an update to every page it makes wrong, in the same commit.
- An entry in [docs/GLOSSARY.md](docs/GLOSSARY.md) for a word the docs use that a reader wouldn't know.
- No new version in `plugin.json`: the maintainer sets it [with the release](#checks). Installs keep their cached copy until the version changes, so CI's `version` job fails a plugin change under an old one.
- A new schema version for a shape it breaks. The old shape stays readable. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#compatibility) lists the shapes and what breaks each.

## Rules

- The plugin has no runtime dependencies. The mod imports nothing from outside the plugin but Claude Code's own `claude-code`. The settings hooks need a POSIX `sh`, and Node.js 18 or later for more than the limits. CI runs them on 18.0.0, and the type check refuses an API that Node.js 18 lacks.
- `hooks/core` decides, and writes what Claude reads, but for a few short texts in `hooks/mod`. It starts nothing, reads no file and calls no Claude Code function, so the mod (`hooks/mod`) and the settings hooks (`classic`) give the same answer.
- A failure lets the event go on. A bug may cost routing, never a tool call, an agent or a session. The exceptions are the refusals under `max_tier` or `min_tier`.
- A claim about Claude Code or a model cites the newest official docs (`code.claude.com/docs`, `platform.claude.com/docs`) or the installed binary. What none of them says is measured: add a case to `tools/facts.py` and name it where the docs say **measured**, or say there that it was measured by hand, and on which version.
- `tools/docs_assets.py` writes the diagrams, the badges, the page heads, the cards in `docs/README.md` and the generated parts of the READMEs, this page, the FAQ, the guide and the site. A hand edit there is lost. Change the script, or `PAGES` in `tools/docs_pages.py` for a new page, and run it.
- `tools/headline.py` writes the figures that the pages quote from the newest benchmark round, with their tables and charts. In a page they stand between marks such as `<!--f saved-->`. Don't type such a figure by hand: [bench/README.md](bench/README.md#renewing-the-figures) says how to renew them.
- A code comment gives a reason the code can't show, with no ticket number and no history. One line is the rule, and two where the reason needs them.

## Commits

- One problem per commit. The subject is a plain sentence that names the change, with no type prefix. The body says what was wrong, why, and what the change does about it.
- No AI or tool attribution in commits, pull requests or files.
- Never force-push `main`.

Contributions are licensed under Apache-2.0, as the project is (section 5 of the [license](LICENSE)), with no CLA or sign-off. [docs/RELEASING.md](docs/RELEASING.md) has the release steps.
