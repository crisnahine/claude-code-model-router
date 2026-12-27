"""Every sentence of the round's page, for every way that the round can come out, written before its first paid run. publish.py fills it from the published records.
SLOTS has for each place its wordings in order, each with what must hold for it: names from facts(), `not x` where x doesn't hold. The first that fits is taken. {name} becomes a figure, [[place]] is
another place. choose() goes the way of the script that wrote the page of the round at `always`."""
import re, textwrap

SESSIONS = {"fable": "Fable 5.2", "opus": "Opus 5.6"}
FOLDER, SITE = "bench/agents", "https://github.com/crisnahine/claude-code-model-router/tree/"
FORBIDDEN = r"(?i)same quality|\bequal|\bup to\b"  # what RULES.md says is never said

SLOTS = {
    "head": [
        (["few"], "This round had too few finished tasks to say anything about cost. [What ran](#every-task) stands below."),
        ([], "| Session, at medium | Without Model Router | With Model Router | Cost of a task with it (95% range) | By the rule | Solved without it | Solved with it |\n| :- | -: | -: | :- | :- | -: | -: |\n[[row fable]]\n[[row opus]]\n\n"
             "The dollars are list prices for {base} tasks, each until it was solved. The ratio counts each task the same.[[hard]]")],
    "row fable": [([], "| Fable 5.2 | {fable_plain} | {fable_plugin} | {fable_ratio} | {fable_word} | {fable_solved_plain} | {fable_solved_plugin} |")],
    "row opus": [([], "| Opus 5.6 | {opus_plain} | {opus_plugin} | {opus_ratio} | {opus_word} | {opus_solved_plain} | {opus_solved_plugin} |")],
    "hard": [(["hard whole"], " One more task is a hard one, and counts only for who solves what."), ([], "")],
    "lack": [
        (["lack"], "\n**The money ended before every task was finished on all four sides.** Missing, and in no figure here:\n\n{lack}\n"),
        ([], "")],

    # ---- what it means
    "means fable": [
        (["few"], "- **It can't say what this build does to the cost.** A verdict on cost needs {least} finished tasks, and {base} of {of} are there."),
        (["fable less"], "- **In a Fable 5.2 session the work cost less with the plugin.** That holds for work that starts agents, which a command asked for here. Where Claude starts none, there is nothing to route, and this page shows no saving."),
        (["fable more"], "- **In a Fable 5.2 session the work cost more with the plugin.** So for work like this the build is no way to save."),
        ([], "- **In a Fable 5.2 session no saving is shown.** The rule asks for one by two counts, the average task and the dollars. At least one of the two ranges also holds a loss. So we claim no saving there.")],
    "means opus": [
        (["few"], ""),
        (["opus less"], "- **In an Opus 5.6 session the work cost less with the plugin.** The verdict above doesn't rest on that."),
        (["opus more"], "- **In an Opus 5.6 session the work cost more with the plugin.** By the rule that alone means that the round isn't won."),
        (["won"], "- **In an Opus 5.6 session no difference in cost is shown.** By the range the work costs {opus_low} to {opus_high} times as much with the plugin. A win doesn't mean that anything was saved there."),
        ([], "- **In an Opus 5.6 session no difference in cost is shown.** By the range the work costs {opus_low} to {opus_high} times as much with the plugin.")],
    "means solved": [
        (["fewer"], "- **It solved fewer tasks in the {fewer} session.** By the rule that alone means that the round isn't won, whatever the work cost."),
        (["split"], "- **Some tasks were solved by one side alone.** [They stand below](#the-tasks-that-one-side-alone-solved), and they don't show that a side solves fewer."),
        (["all solved"], "- **Every run was solved.** So these tasks are too easy to show a loss of quality."),
        ([], "- **No task was solved by one side alone.** That is one run a task on each side, and it doesn't show that both solve as many.")],
    "means opus enough": [([], "- **It doesn't show that this work needs Fable.** In [an earlier round](BENCHMARK_0.3.1.md) Opus 5.6 alone solved the same 20 tasks. Here a plain Opus session solved {opus_solved_plain}[[opus price]].")],
    "opus price": [(["few"], ""), ([], ", and its {base} tasks cost {opus_plain}")],

    # ---- before you quote this
    "quote won": [
        (["won"], "- **A win allows a loss in the Opus session.** Say the plugin saves in the Fable session what it saved before, and costs 15% more in the Opus session. The round would still be won in about 45 of 100 cases. We counted that [before the round][odds]."),
        (["few"], ""),
        ([], "- **A round can miss a saving.** Say the plugin costs 20% less in the Fable session, and no more in the Opus session. The round would be won in about half of all cases. We counted that [before the round][odds].")],
    "quote unsolved": [
        (["never", "not few"], "- **{never} never got to an end that a person would take.** By session: {never_by}. Each is charged one more plain run of its task. Without that charge the work cost {alone}."),
        (["never"], "- **{never} never got to an end that a person would take.** By session: {never_by}."),
        ([], "- **No run was charged for being unsolved.** Each got to an end that a person would take.")],
    "quote hidden": [
        (["hidden"], "- **{hidden} looked finished and failed the task's own check.** By session: {hidden_by}. A person would have seen nothing wrong. Such a run gets no follow-up and no charge, and counts as not solved."),
        ([], "- **No run looked finished and failed the task's own check.**")],
    "quote forced": [
        (["forced"], "- **Runs with a session that was ended by force.** By its time: {time_by}. For its price: {dear_by}. A reply that was cut off can be missing from the price of such a run."),
        ([], "- **No session was ended by its time or for its price.**")],
    "quote idle": [(["idle"], "- **{idle} started no agent,** though the command asks for some. By session: {idle_by}. They count."), ([], "")],
    "quote aside": [
        (["aside"], "- **{aside} set aside as no result,** in all steps. The reasons: {aside_by}. They cost {aside_usd}, which is in no comparison here."),
        ([], "- **No run was set aside.**")],
    "quote machine": [
        (["busy"], "- **{busy} began or ended on an overloaded Mac.** By session: {busy_by}. They count as they came out."),
        ([], "- **No run began or ended on an overloaded Mac.**")],
    "quote refused": [
        (["refused"], "- **Refused tool calls:** nobody was there to approve one. Claude Code refused some: {refused_by}. What that did to the cost isn't known."),
        ([], "- **Claude Code refused no tool call.**")],

    "split": [
        (["split"], "## The tasks that one side alone solved\n\nThe rule ran such a task twice more on both sides of its session. These runs never enter the cost. Its sentences are:\n\n{split_lines}\n"),
        ([], "")],
    "tables": [
        (["few"], "## Every task\n\nDollars until the task was solved. Too few tasks were finished, so these figures say nothing about cost.\n\n{every_task}\n"),
        ([], "## Who did the work\n\nWhat the runs on the {base} tasks spent. The main conversation and the agents together are what was spent, with no charge for an unsolved run.\n\n{who_table}\n\n"
             "## By kind of work\n\nDollars until the tasks were solved. A kind has few tasks, so this shows where to look next and proves nothing.\n\n{kind_table}\n\n"
             "## Every task\n\nDollars until the task was solved. In the Fable session {fable_cheaper} of the {base} tasks cost less with Model Router, and in the Opus session {opus_cheaper}.\n\n{every_task}\n")],
}

PAGE = """# {title}

**{verdict}**

{failed}[[head]]
[[lack]]

"Won" is by [a rule fixed before any paid run][rule]. It asks for a lower cost in the Fable session. In neither session may the plugin cost more or solve fewer tasks.

## What it means

[[means fable]]
[[means opus]]
[[means solved]]
[[means opus enough]]
- **It is no forecast of your bill.** We chose the work, and a command started the agents.

## The result in the rule's own words

These sentences were fixed before the first paid run, and the reading put the figures in.

```text
{fence}
```

## Before you quote this

Where this section counts runs, they are the {counted} runs of `main` that the figures rest on.

- **The plugin was tuned on these tasks.** Its guide for agents has a line for Sonnet. We widened it after we had read 84 sessions on the same 20 tasks. So the round says whether this build saves on them, and not how much it saves on other work.
- **It judges the build as a whole.** Since the round before, the guide has moved to a place under the list of agents. Some of its words have changed, and agents start with less to read. The round can't tell which of these did what.
- **One run a task and side.** The ranges allow for how much the tasks differ. They can't show how a single task would come out a second time.
- **Who solves more is hardly tested.** By the first runs alone, the rule says "solves fewer" only from 6 tasks to none on. `again` can say it of a single task.
[[quote won]]
- **The price of a run** is read from its transcripts. Where a session ended by itself, Claude Code's own total differs from it by {gap} at most.
[[quote unsolved]]
[[quote hidden]]
[[quote idle]]
[[quote forced]]
[[quote refused]]
[[quote aside]]
[[quote machine]]
- **`tests-that-catch-pools` isn't in the cost.** It is the hard task, and counts only for who solves what.
- **What the choosing adds isn't shown.** No side simply put every agent on Opus.
- **List prices.** All costs are at Anthropic's [list prices](../bench/prices.json). A plan, a discount or a cloud provider counts in another way.

[[split]]
[[tables]]
## How it ran

- **What was measured:** Model Router at [`{commit9}`]({site}{commit}), with its options as they come, on Claude Code {claude}, {date}. In a clone, `git diff --stat {commit9} -- plugins/model-router` names the files that have changed since.
- **What this round judged:** the guide for agents.
- **The sessions:** plain Claude Code and the plugin, each in a session on Fable 5.2 and in one on Opus 5.6, all at medium effort. The guide has another text in each of the two, so both ran.
- **The work was set off by a command that starts agents,** the same text on all sides. It names no model, no effort and no price. Each task ran once on every side, in an order drawn by lot.
- **The tasks** are those of the two rounds before. 16 are in [`bench/tasks/`](../bench/tasks). The other 5 aren't published, and one of them is the hard task.
- **Cost until solved:** all that a run spent at list price, with its agents and follow-ups. A failure that a person would see went back to the session, at most twice, and then to one new session.
- **Solved** means that the task's check passes, and that a person would have seen nothing wrong.
- **The machine.** No run began on an overloaded Mac, on a battery under 50% without mains, or with under 5 GiB free on the disk. A check that a signal ended ran again, three times at most.
- **One look:** nothing by side was shown before the last run of `main` was in.
- **The money:** {money}.
- **Time isn't compared,** since four runs worked side by side.

## How to check it

The rule, the records and the scripts are in [`{folder}/`](../{folder}). This prints the reading again from the records, and below it the other figures of this page. It makes no paid call:

```bash
python3 {folder}/recount.py
```

- `RULES.md` is the rule, word for word. It is first published with the result, so that it came first rests on our own records. Each line of `runs.csv` has its hash, `{rules_hash}`, which takes in the file's name. This prints it:

  ```bash
  python3 -c "import hashlib;b=open('{folder}/RULES.md','rb').read();print(hashlib.sha256(b'RULES.md\\0'+b+b'\\0').hexdigest()[:16])"
  ```

- `runs.csv` has a line for each run, also for one set aside. `conversations.csv` has one for each main conversation and each agent of the runs that count.
- **This page's words** were written before the round, for each way that it could come out. They are in `pagewords.py`, and `publish.py` picked them by the records.
- **Not published:** what the runs answered and changed, their transcripts, and 5 of the tasks. So you can count the grades again, and not give them again.
- The scripts are the ones that ran, but for {lines} lines that named folders of one machine.

[rule]: ../{folder}/RULES.md
[odds]: ../{folder}/RULES.md#how-often-the-rule-is-wrong
"""

SECTION = """## The round on work with agents

`agents/` holds the round of [{page}](../{page}): 21 tasks, each set off by a command that starts agents, with and without the plugin, in a Fable 5.2 session and in an Opus 5.6 session at medium. It has a rule and scripts of its own, so `run.py` and `analyze.py` don't read it.

| File | What it is |
| :-- | :-- |
| `RULES.md` | The rule, word for word as it was fixed before the first paid run. |
| `runs.csv` | One line for each run, also for one set aside. `visible_ok` is 1 where a person would see nothing wrong, and `solved` where the check passed too. `sessions` says how each of its sessions ended: `end` is by itself, the others are by force. `left` counts the jobs that each left behind. `usd` is the price by the transcripts, and `usd_gap` the most by which it differs from Claude Code's own total for a session that ended by itself. `load_start` and `load_end` have what a fixed small job took and its CPU time, in seconds. |
| `conversations.csv` | One line for each main conversation and each agent of the runs that count: what it was started for, its model, effort, tokens and cost. |
| `recount.py` | Reads both files by the rule and prints the reading, and then the page's other figures. No paid call. |
| `rule.py`, `read.py`, `sim.py` | The rule as code, the reading, and how often the rule is wrong. |
| `run.sh`, `conf.py`, `step.py`, `loop.py`, `money.py` | The round itself: what runs, in which order, until when, and what it may cost. |
| `commands/` | The four commands that set the tasks off. |
| `prove.py`, `fake.py`, `api.py` | Free proofs of all that, with a stand-in for `claude` and one for the API. |
| `pagewords.py`, `publish.py`, `judged.py` | The page's words for each way that the round could come out, what wrote the page, and what looks at the build that goes out. |
| `FROZEN.json` | The hashes that the scripts, the rule, the plugin and the tasks had as the round began. |

The scripts here differ from those hashes in {lines} lines that named folders of one machine. Sixteen of the tasks are in [`tasks/`](tasks). The other five aren't in this repository, so the round can't be run again from here as it was.
"""


def met(needs: list, known: dict) -> bool:
    return all(not known[n[4:]] if n.startswith("not ") else known[n] for n in needs)


def choose(name: str, known: dict) -> str:
    """The wording of a place, with those of the places inside it."""
    for needs, text in SLOTS[name]:
        if met(needs, known):
            return re.sub(r"\[\[([^\]]+)\]\]", lambda m: choose(m[1], known), text)
    raise SystemExit(f"no wording for {name}")


def facts(f: dict) -> dict:
    """What the wordings go by, each true or false."""
    words, why = {s: f["costs"][s]["word"] for s in SESSIONS}, f["why"]
    some = lambda name: any(f[name].values())  # noqa: E731
    return {"won": not why, "few": "too few" in why, "fable less": words["fable"] == "costs less", "fable more": words["fable"] == "costs more", "opus less": words["opus"] == "costs less", "opus more": words["opus"] == "costs more",
            "fewer": any(w.startswith("fewer") for w in why), "split": bool(f["split"]), "all solved": all(n == f["whole"] for n in f["solved"].values()), "hard whole": bool(f["hard"]), "lack": bool(f["lack"]), "never": some("never"),
            "hidden": some("hidden"), "forced": some("time") or some("dear"), "idle": some("idle"), "aside": bool(f["aside"]), "busy": some("busy"), "refused": some("refused")}


def runs(n: int) -> str:
    return "1 run" if n == 1 else f"{n} runs"


def page(f: dict, about: dict) -> str:
    """The whole page. `f` is what `recount.py json` prints, and `about` has what the records don't: title, date, commit, claude, lines."""
    known, usd = facts(f), lambda v: f"${v:,.2f}"
    side = lambda a: f"{SESSIONS[a.split('-')[1]]} {'with' if a.startswith('plugin') else 'without'}"  # noqa: E731
    by = lambda name: ", ".join(f"{n} in {side(a)}" for a, n in f[name].items() if n) or "none"  # noqa: E731
    ratio = lambda c: f"{c['ratio'][0]:.2f} times ({c['ratio'][1]:.2f} to {c['ratio'][2]:.2f})" if c["ratio"] else "none"  # noqa: E731
    cells = lambda row: "| " + " | ".join(map(str, row)) + " |"  # noqa: E731
    heads = [side(a) for a in f["until"]]
    quality = f["said"].get("QUALITY", [])
    lost = [s for s in quality if re.search(r": with Model Router \d of 3 runs failed, and without it none|It counts as a task that Model Router fails", s)]
    fence = [line for kind in ("VERDICT", "QUALITY", "COST", "SOLVED", "ALWAYS") for one in f["said"].get(kind, []) for line in textwrap.wrap(one, 108, break_long_words=False, break_on_hyphens=False)]
    given = {
        **about, "commit9": about["commit"][:9], "site": SITE, "folder": FOLDER, "rules_hash": f["rules_hash"], "verdict": f["said"]["VERDICT"][0], "failed": "".join(f"- {one}\n" for one in lost) + "\n" * bool(lost), "fence": "\n".join(fence),
        "split_lines": "\n".join(f"- {one}" for one in quality if not one.startswith("Every side")), "gap": usd(f["gap"]), "counted": f["whole"] * len(f["until"]), "base": f["base"], "of": f["of"], "least": f["least"], "lack": "\n".join(f"- `{t}`" for t in f["lack"]),
        "fewer": " and in the ".join(SESSIONS[w[9:]] for w in f["why"] if w.startswith("fewer")), "alone": " and ".join(f"{ratio(c)} in the {SESSIONS[s]} session" for s, c in f["alone"].items()),
        "refused_by": by("refused"), "aside_by": ", ".join(f"{n} for `{k}`" for k, (n, _) in f["aside"].items()), "aside_usd": usd(sum(v for _, v in f["aside"].values())),
        "aside": (lambda n: f"{runs(n)} {'was' if n == 1 else 'were'}")(sum(n for n, _ in f["aside"].values())),
        "money": ", ".join(f"{runs(n)} of `{s}` cost {usd(v)}" for s, (n, v) in f["money"].items() if n) + " at list price", "who_table": "\n".join([cells(["Session", "Main conversation", "Agents", "Spent on agents", "They ran on"]), "| :- | -: | -: | -: | :- |",
            *(cells([side(a), usd(w["main"]), w["agents"], usd(w["usd"]), ", ".join(f"{n} on {m}" for m, n in w["on"]) or "none"]) for a, w in f["who"].items())]),
        "kind_table": "\n".join([cells(["Kind of work", "Tasks", *heads]), "| :- | -: " + "| -: " * len(heads) + "|", *(cells([k, v["tasks"], *map(usd, v["usd"].values())]) for k, v in f["kinds"].items() if v["tasks"])]),
        "every_task": "\n".join([cells(["Task", "Kind", *heads]), "| :- | :- " + "| -: " * len(heads) + "|", *(cells([f"`{t}`" + ", read apart" * v["hard"], v["kind"], *(f"{c:.2f}" + ("" if ok else " (not solved)") for c, ok in v["cells"].values())])
                                                                                                                for t, v in sorted(f["tasks"].items(), key=lambda x: (x[1]["hard"], x[1]["kind"], x[0])))]),
        **{k: runs(sum(f[k].values())) for k in ("never", "hidden", "idle", "busy")}, **{f"{k}_by": by(k) for k in ("never", "hidden", "idle", "busy", "time", "dear")}}
    for s in SESSIONS:
        cost = f["costs"][s]
        given.update({f"{s}_ratio": ratio(cost), f"{s}_word": cost["word"], f"{s}_low": f"{cost['ratio'][1]:.2f}" if cost["ratio"] else "", f"{s}_high": f"{cost['ratio'][2]:.2f}" if cost["ratio"] else "", f"{s}_cheaper": f["cheaper"][s],
                      **{f"{s}_{p}": usd(f["until"][f"{p}-{s}"]) for p in ("plain", "plugin")}, **{f"{s}_solved_{p}": f"{f['solved'][f'{p}-{s}']} of {f['whole']}" for p in ("plain", "plugin")}})
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"\{(\w+)\}", lambda m: str(given[m[1]]), _filled(known)))


def rows(f: dict, page: str, month: str) -> list:
    """The two lines of this round in the table of all rounds (docs/BENCHMARKS.md): what was compared, the verdict, the cost and who solved what."""
    known, out = facts(f), []
    for s, what in (("fable", f"[Fable 5.2 and Opus 5.6, work with agents, {month}]({page.split('/')[-1]}): the same tasks with a newer build, in a Fable 5.2 session at medium effort"), ("opus", "The same round: in an Opus 5.6 session")):
        cost = f["costs"][s]
        by_rule = "" if known["few"] else f": {cost['word']}" if s == "fable" else cost["word"][0].upper() + cost["word"][1:]
        verdict = ("**Won**" if known["won"] else "**Not won**") + ", by a rule fixed first" + by_rule if s == "fable" else by_rule or "Not said"
        spent = "Too few tasks were finished" if known["few"] else f"{cost['ratio'][0]:.2f} times as much per task over {f['base']} of them ({cost['ratio'][1]:.2f} to {cost['ratio'][2]:.2f})"
        out.append(f"| {what} | {verdict} | {spent} | {f['solved'][f'plugin-{s}']} of {f['whole']}, against {f['solved'][f'plain-{s}']} |")
    return out


def _filled(known: dict) -> str:
    """PAGE with its places filled. A place that has nothing to say takes its line with it."""
    out = []
    for line in PAGE.split("\n"):
        alone = re.fullmatch(r"\[\[([^\]]+)\]\]", line)
        text = re.sub(r"\[\[([^\]]+)\]\]", lambda m: choose(m[1], known), line)
        out += [] if alone and not text else [text]
    return "\n".join(out)
