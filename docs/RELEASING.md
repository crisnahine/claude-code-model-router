<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="../CONTRIBUTING.md">Contributing</a></p>
<!-- End of page head. -->

# Releasing

Work the steps in order, and tick each one only once it is checked.

1. Set the version in `plugins/model-router/.claude-plugin/plugin.json`, the one manifest that holds it. Installs keep their cached copy until the version changes, so never reuse one. CI's `version` job fails a pull request that does.
2. Add a section headed `## <version> - <date>` to `CHANGELOG.md`, dated the release day, that says what the release is. The next step stops without it.
3. Run `python3 tools/docs_assets.py`. It writes the version, the date and the Claude Code floor into the badges, the READMEs, the FAQ, the guide and the site.
4. Move the support window to the newest Claude Code release and the one before it. Read them just before step 6 starts, and keep that pair until the release is out. Every published version counts, whatever its tag. This prints the two, older first:

   ```bash
   npm view @anthropic-ai/claude-code versions --json | node -e 'const v=[].concat(JSON.parse(require("fs").readFileSync(0,"utf8"))).filter(s=>/^\d+\.\d+\.\d+$/.test(s)).sort((a,b)=>{const x=a.split("."),y=b.split(".");for(let i=0;i<3;i++)if(x[i]-y[i])return x[i]-y[i];return 0});console.log(v.slice(-2).join(" "))'
   ```

   The pair goes in these places. `tests/test_ci.py` checks them against the baseline:
   - `supported_claude_code` in `compat/baseline.json`, older first.
   - The `claude-code` matrix of the `validate` and `probe` jobs in `ci.yml`, and the newer one in the `live` job's `claude-code@` pin.
   - The older one as the `engines` floor in `plugin.json`. Then run step 3 again.
   - The line `Model Router supports Claude Code <newer> and <older>, the two newest releases when this version's checks began.` in `README.md`, the plugin's README, `docs/GUIDE.md`, `CONTRIBUTING.md` and `site/index.html`.
   - The render tests row of `docs/TESTING.md` and the `engines` row of `docs/CLAUDE_CODE_DOCS.md`.

   No test checks these two:
   - The versions that refuse to load the plugin, `2.1.323 to <floor less one>`, in `docs/FAQ.md`. Run step 3 again after it.
   - The floor, that range and the support line in the new section of `CHANGELOG.md`.

   Then review what the newer version changed. Run `python3 tools/upstream_check.py --baseline compat/baseline.json`, read the changelog entry and each page it lists, and run it again with `--write`. That leaves `supported_claude_code` as it is.
5. Update what else went stale:
   - The pages and skill files. `git grep -nF <old version>` finds the lines that name the old version or floor. The changelog and the test fixtures keep theirs.
   - `docs/PERFORMANCE.md`, when the hooks, the scripts, the notes or the stored state changed. Measure again with `python3 bench/overhead.py`, which is free. `docs/SECURITY.md` says what is stored.
   - `bench/prices.json`, against the [list prices](https://platform.claude.com/docs/en/about-claude/pricing). Only the benchmark uses it.
6. Run the gates in [TESTING.md](TESTING.md) and fill in its latest results. If routing or delegation changed since the last release, run the [live evals](TESTING.md#live-evals) too. `gh workflow run ci.yml --ref <branch>` runs CI on a branch with no pull request, without the `version` and `live` jobs.
7. Open the release pull request, with a closing keyword for each issue (`Closes #1, closes #2`). When its CI is green, merge it into `main`, the branch installs read the marketplace from.
8. Check CI on the merge commit with `gh run list --commit <sha>`. A push to `main` that changes `site/`, `docs/assets/` or `pages.yml` also deploys the site: `gh run list --workflow pages.yml --limit 1`.
9. Tag the merge commit and push the tag: `git tag -a v<version> <sha> -m "Model Router <version>"`, then `git push origin v<version>`. No workflow runs on a tag.
10. Save the changelog section to a file and create the release: `gh release create v<version> --verify-tag --title "Model Router <version>" --notes-file <file>`.
11. Check with `gh release view v<version>` that the release exists, isn't a draft and carries the notes, and with `gh issue view <number>` that each issue is closed.
