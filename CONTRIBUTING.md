<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="docs/README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="CHANGELOG.md">Changelog</a> &nbsp;&middot;&nbsp; Next: <a href="docs/RELEASING.md">Releasing</a></p>
<!-- End of page head. -->

# Contributing

## Set up

You need Node.js 22.15 or later, Python 3.9 or later and Claude Code 2.1.356 or later. The plugin is TypeScript and two shell scripts. Python runs only what is around it: the benchmark, the docs tools and their tests. Model Router supports Claude Code 2.1.357 and 2.1.356, the two newest releases when this version's checks began.

Branch from `main`. To try a change in a session, run `claude --plugin-dir ./plugins/model-router`. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) shows where each part is and why it is that way.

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
python3 tools/docs_assets.py --check
python3 bench/analyze.py "bench/results/*.jsonl" --out docs/BENCHMARKS.md --check
python3 tools/live_probe.py
python3 tools/live_check.py --scripted
python3 tools/skill_probe.py
```

They call no model and spend nothing. The type check and the bundle need `npm` and the network, and install what they use in a temporary folder. The last three need `claude` on your `PATH`. CI runs all of them, the version check on pull requests only. [docs/TESTING.md](docs/TESTING.md) says what each checks.

- After a change under `hooks/core` or `classic`, run `sh tools/bundle.sh` and commit `scripts/router.mjs` with the change. The settings hooks run that file.
- After a change to routing or delegation, run the paid [live evals](docs/TESTING.md#live-evals) before a release. CI has no job for them.
- A change to the table of models also updates the eval cases and their graders. `tests/test_eval_cases.py` and `tests/mod/shipped.test.ts` check the cases with no model call.

A daily workflow compares Claude Code's releases and docs with `compat/baseline.json`, and opens one issue when something changed. Review it with `/refresh` in this repository, then run `python3 tools/upstream_check.py --baseline compat/baseline.json --write` in the same pull request. Its `newest` job validates and type-checks the plugin against the newest Claude Code. That job opens no issue, so a failed run is the only sign.

## What a change must include

- Its tests, and an update to every page it makes wrong, in the same commit.
- An entry in [docs/GLOSSARY.md](docs/GLOSSARY.md) for a word the docs use that a reader wouldn't know.
- A new version in `plugin.json` when it touches `plugins/model-router/` (its `README.md` aside). Installs keep their cached copy until the version changes, and CI's `version` job fails a reused one.
- A new schema version for a shape it breaks. The old shape stays readable. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#compatibility) lists the shapes and what breaks each.

## Rules

- The plugin has no runtime dependencies. The mod imports nothing from outside the plugin. The settings hooks need a POSIX `sh`, and Node.js 18 or later for more than the limits.
- `hooks/core` decides, and writes what Claude reads. It starts nothing, reads no file and calls no Claude Code function, so the mod (`hooks/mod`) and the settings hooks (`classic`) give the same answer.
- A failure lets the event go on. A bug may cost routing, never a tool call, an agent or a session. The exceptions are the refusals under `max_tier` or `min_tier`.
- A claim about Claude Code or a model cites the newest official docs (`code.claude.com/docs`, `platform.claude.com/docs`) or the installed binary. Mark behavior with no primary source as observed, with the Claude Code version it was seen on.
- `tools/docs_assets.py` writes the diagrams, the badges, the page heads, the cards in `docs/README.md` and the generated parts of the READMEs, the FAQ, the guide and the site. A hand edit there is lost. Change the script, or `PAGES` in `tools/docs_pages.py` for a new page, and run it.
- A code comment gives a reason the code can't show, in one line, with no ticket number and no history.

## Commits

- One problem per commit. The subject is a plain sentence that names the change, with no type prefix. The body says what was wrong, why, and what the change does about it.
- No AI or tool attribution in commits, pull requests or files.
- Never force-push `main`.

Contributions are licensed under Apache-2.0, as the project is (section 5 of the [license](LICENSE)), with no CLA or sign-off. [docs/RELEASING.md](docs/RELEASING.md) has the release steps.
