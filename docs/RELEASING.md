<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="../CONTRIBUTING.md">Contributing</a></p>
<!-- End of page head. -->

# Releasing

A change to the plugin reaches `main` only as a release. So begin with a branch from `main`, and merge the pull requests that wait for this release into it.

Work the steps in order, and tick each one only once it is checked.

1. Set the version in `plugins/model-router/.claude-plugin/plugin.json`, the one manifest that holds it. Installs keep their cached copy until the version changes, so never reuse one. CI's `version` job fails a pull request that does. The bug form names the version too, and `tests/test_shipped.py` fails until it does. No page for readers names it beside a benchmark. After a new round, follow [these steps](../bench/README.md#renewing-the-figures). One command renews the figures, tables and charts between marks, and the steps name what is typed by hand.
2. In `CHANGELOG.md`, turn `## Unreleased` into `## <version> - <date>`, dated the release day, and say under it what the release is. Keep `## Unreleased` until that day: without it `tests/test_won.py` fails while a protected part waits for its round or a page has a place to fill. If that version has a section already, move the lines into it, set its date and take `## Unreleased` out. The next step stops without the version's heading, and step 7 while `## Unreleased` is still there.
3. Run `python3 tools/docs_assets.py`. It writes the version, the date and the Claude Code floor into the badges, the READMEs, `CONTRIBUTING.md`, the FAQ, the guide and the site.
4. Move to the newest Claude Code release. Look once more just before step 7, and if a newer one is out, do steps 4 and 5 again. From then on keep it until the release is out. The floor is the oldest version that the plugin still works on and CI runs. It is never above the copy that the newest desktop app brings, which its Code tab shows under `/status` and which can be a few versions behind. Every published version counts, whatever its tag:

   ```bash
   npm view @anthropic-ai/claude-code versions --json | node -e 'const v=[].concat(JSON.parse(require("fs").readFileSync(0,"utf8"))).filter(s=>/^\d+\.\d+\.\d+$/.test(s)).sort((a,b)=>{const x=a.split("."),y=b.split(".");for(let i=0;i<3;i++)if(x[i]-y[i])return x[i]-y[i];return 0});console.log(v[v.length-1])'
   ```

   It goes in these places, which `tests/test_ci.py` checks against the baseline:
   - `claude_code_version` in `compat/baseline.json`.
   - `SUPPORTED` at the top of `ci.yml`.
   - The floor, where it moves: `engines` in `plugin.json` and `OLDEST` in `ci.yml`. Then run step 3 again. Run the probes and facts on both versions either way.
   - `TYPES_COMMIT` in `tests/mod/typecheck.sh`: the [newest commit of the mod types](https://github.com/anthropics/claude-code/commits/main/mods/types/claude-code.d.ts), and the version in the comment above it.
   - The line `This version was checked on <version>, the newest Claude Code in the terminal, VS Code and the desktop app when the checks began.`, in `README.md`, the plugin's README, `docs/GUIDE.md`, `CONTRIBUTING.md` and `site/index.html`. For a desktop app that is behind, write `in the terminal and VS Code, and on <its copy>, the newest in the desktop app, when the checks began`.
   - The render tests row of `docs/TESTING.md`. In `docs/CLAUDE_CODE_DOCS.md`, the `engines` row and the floor in the first paragraph.

   No test checks these two:
   - The versions that refuse to load the plugin, `2.1.323 to <the release before the floor>`, in `docs/FAQ.md`. Run step 3 again after it.
   - The floor, that range and the support line in the new section of `CHANGELOG.md`.

   Then review what the version changed. Run `python3 tools/upstream_check.py --baseline compat/baseline.json`, read the changelog entry and each page it lists, and run it again with `--write`, which never lowers `claude_code_version`.
5. Update what else went stale:
   - The pages and skill files. `git grep -nF <old version>` finds the lines that name the old version or floor. The changelog and the test fixtures keep theirs. A line in `docs/CLAUDE_CODE_DOCS.md` or `docs/SECURITY.md` that says **measured** gets the new version only once `python3 tools/facts.py` has passed on it. What they mark as measured by hand is measured again by hand.
   - `docs/PERFORMANCE.md`, when the hooks, the scripts, the notes or the stored state changed. Measure again with `python3 bench/overhead.py`, which is free. `docs/SECURITY.md` says what is stored.
   - `bench/prices.json`, against the [list prices](https://platform.claude.com/docs/en/about-claude/pricing). Only the benchmark uses it.
6. Check that the design is still [the one that won](STRATEGY.md):
   - Did a new model come out since the last release? Then first do what [the strategy](STRATEGY.md#when-a-new-model-comes-out) says for its family.
   - Run `python3 tools/won.py`. No protected part may be `CHANGED` or `pending`. If none is, the release needs [no new round](STRATEGY.md#when-a-new-round-is-due) and no new page of one.
7. Run the gates in [TESTING.md](TESTING.md). If routing, or what Claude reads of agents, changed since the last release, run the [live evals](TESTING.md#live-evals) too. Run the gates on a real model and by hand first, and fill in their rows: while a page has a place to fill, the unit tests fail here and in CI. `gh workflow run ci.yml --ref <branch>` runs CI on a branch with no pull request, without the `version` and `live` jobs.
   - Fill in the latest results on that page, with the commit that CI ran at. A later change to the plugin needs new results.
   - Commit that, then run `python3 tools/won.py --release origin/main`. It fails while one of these is so:
     - A protected part has no won round (for the option defaults the maintainer's decision will do), or does something else than the build that its round measured. The check plays that build again, so it needs Node.js 22.15 or later, and the build's commit in the history.
     - The plugin isn't the one that CI ran at.
     - A page has a place marked `<!-- to fill: ... -->`, or the changelog still has `## Unreleased`.

   CI's `version` job runs the same check on the pull request.
8. Open the release pull request, with a closing keyword for each issue (`Closes #1, closes #2`). Then wait for its CI with `gh pr checks <number> --watch`, which ends with an error when a check failed. A macOS job shown as cancelled with no step run got no runner from GitHub within 15 minutes, and `all` then fails too. Start such jobs again with `gh run rerun <run id> --failed`, which runs `all` again as well, until each one has run.
9. Merge it into `main` once its check `all` is green, and never before. Use a merge commit and no squash, so that the build that a round measured stays in the history. The merge is the release: installs read the marketplace from `main`. With [the ruleset below](#the-ruleset-for-main) on, GitHub refuses any other merge.
10. Check CI on the merge commit with `gh run list --commit <sha>`. If it fails there, release the fix under a new version. A push to `main` that changes `site/`, `docs/assets/` or `pages.yml` also deploys the site: `gh run list --workflow pages.yml --limit 1`. GitHub looks only at the first files of a very long list, so a merge with thousands of them may start no deployment. Start it by hand then: `gh workflow run pages.yml --ref main`.
11. Tag the merge commit and push the tag: `git tag -a v<version> <sha> -m "Model Router <version>"`, then `git push origin v<version>`. No workflow runs on a tag, so check first that it names the version it holds: `git show v<version>:plugins/model-router/.claude-plugin/plugin.json | grep '"version"'`.
12. Save the changelog section to a file and create the release: `gh release create v<version> --verify-tag --title "Model Router <version>" --notes-file <file>`.
13. Check with `gh release view v<version>` that the release exists, isn't a draft and carries the notes, and with `gh issue view <number>` that each issue is closed.

## The ruleset for `main`

A file in the repository can't stop a merge. The owner switches this on once, under Settings, Rules, Rulesets, New ruleset, New branch ruleset:

| Setting | Value |
| :- | :- |
| Enforcement status | Active |
| Bypass list | Empty |
| Target branches | Include default branch |
| Restrict deletions | On |
| Block force pushes | On |
| Require a pull request before merging | On, with 0 required approvals: GitHub lets nobody approve their own pull request |
| Require status checks to pass before merging | On, with the one check `all` from GitHub Actions, and with "Require branches to be up to date before merging" |

`all` is the last job of `ci.yml`. It passes where every job but the paid `live` one did, so a new job or another Python version changes nothing here. A run started by hand doesn't count for a pull request.

`gh api repos/crisnahine/claude-code-model-router/rules/branches/main` lists the rules in force. An empty list means that `main` is open.
