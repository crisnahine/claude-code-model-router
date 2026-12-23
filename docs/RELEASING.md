<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="../CONTRIBUTING.md">Contributing</a></p>
<!-- End of page head. -->

# Releasing

Work the steps in order, and tick each one only once it is checked.

1. Set the version in `plugins/model-router/.claude-plugin/plugin.json`, the one manifest that holds it (`.claude-plugin/marketplace.json` has none). Installs keep their cached copy until the version changes, so never reuse one. CI's `version` job (`tools/plugin_version.py`) fails a pull request whose version a `v*` tag holds or `main` has carried since its first tag.
2. Add a section headed `## <version> - <date>` to `CHANGELOG.md`, dated the release day, saying what the release is. `tools/docs_assets.py` stops when the plugin's version has no such section.
3. Run `python3 tools/docs_assets.py`. It writes the version into the version badge, its alt text in `README.md` and `site/index.html` and the site's `softwareVersion`, the changelog date into the site, and the `engines` floor into the Claude Code badge, both READMEs, `docs/FAQ.md`, `docs/GUIDE.md`, `site/index.html` and `site/llms.txt`.
4. Update what goes stale, ticking each item below on its own:
   - The prose: the options in `README.md` and `docs/GUIDE.md`, `docs/ARCHITECTURE.md`, the skill files, `docs/ROADMAP.md`, and every line the script doesn't write that names the old version or floor (`git grep -nF <old>` finds them, the changelog and test fixtures aside).
   - Prices: check `bench/prices.json` against the list prices on https://platform.claude.com/docs/en/about-claude/pricing, and add any new model. Only the bench uses them.
   - Performance: when the hooks, the launcher or the stored state changed, remeasure with `python3 bench/overhead.py` (local and free) and update `docs/PERFORMANCE.md`, and `docs/SECURITY.md` for stored state.
   - The support window: move it to the newest Claude Code release and the one before it, read just before the gates in step 5 start, and keep that pair until the release is out. A Claude Code release published after that waits for the next Model Router release, unless it breaks the plugin. Every published version counts, whatever its tag (`latest` and `next` can sit on different releases), and a number that was never published is not one. This prints the two highest, older first: `npm view @anthropic-ai/claude-code versions --json | node -e 'const v=[].concat(JSON.parse(require("fs").readFileSync(0,"utf8"))).filter(s=>/^\d+\.\d+\.\d+$/.test(s)).sort((a,b)=>{const x=a.split("."),y=b.split(".");for(let i=0;i<3;i++)if(x[i]-y[i])return x[i]-y[i];return 0});console.log(v.slice(-2).join(" "))'`.
   - The baseline: write them, older first, in `supported_claude_code` in `compat/baseline.json`.
   - CI: make the same two versions the `claude-code` matrix of the `validate` job and of the `probe` job in `ci.yml`, and the newer one the `claude-code@` pin of the `live` job.
   - The floor: make the older one the `engines` floor in `plugin.json`, and run step 3 again for the badge and READMEs.
   - The support line: put the pair in the line `Model Router supports Claude Code <newer> and <older>, the two newest releases when this version's checks began.` in `README.md`, the plugin's README, `docs/GUIDE.md`, `CONTRIBUTING.md` and `site/index.html`, and in the validate row of `docs/TESTING.md` and the `engines` row of `docs/CLAUDE_CODE_DOCS.md`. `tests/test_ci.py` checks each of these against `compat/baseline.json`.
   - The FAQ range, which `git grep` on the old floor misses: `docs/FAQ.md` gives the versions that refuse to load the plugin from its GitHub marketplace as `2.1.323 to <floor less one>`, and step 3 copies that answer into the site.
   - The changelog, which `git grep` on the old floor also misses: in `CHANGELOG.md`, the new version's section names the floor in its first line and in the `engines` bullet, which also gives that range. The same bullet carries the support line.
   - The review: mark the newer version as reviewed. Run `python3 tools/upstream_check.py --baseline compat/baseline.json`, read the new release's changelog entry and each page it lists, and run it again with `--write`, which writes the newest release in `claude_code_version` and leaves `supported_claude_code` alone.
5. Run the gates in [TESTING.md](TESTING.md) locally and fill in its latest results. If routing or delegation changed since the last release, run the live evals too, by hand: that run is the release's eval. Starting CI on the release branch with `gh workflow run ci.yml --ref <branch>` runs every job but `version` and `live` on a branch with no pull request. The `live` job runs only with `-f live=true`.
6. Open the release pull request, naming each issue it closes with its own keyword (`Closes #1, closes #2`). When its CI is green, merge it into `main`, the branch installs read the marketplace from.
7. Check CI on the merge commit with `gh run list --commit <sha>`. A push to `main` that changes `site/`, `docs/assets/` or `pages.yml` also deploys the site. Check that with `gh run list --workflow pages.yml --limit 1`.
8. Tag the merge commit and push the tag: `git tag -a v<version> <sha> -m "Model Router <version>"`, then `git push origin v<version>`. No workflow runs on a tag.
9. Save the changelog section to a file and create the release: `gh release create v<version> --verify-tag --title "Model Router <version>" --notes-file <file>`.
10. Check with `gh release view v<version>` that the release exists, isn't a draft and carries the notes, and with `gh issue view <number>` that each issue closed.
