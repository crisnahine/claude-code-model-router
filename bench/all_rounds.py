"""The start of docs/BENCHMARKS.md: the newest results in words, and a table with a row for each round that has a page. Older rounds are typed here by hand."""
from __future__ import annotations

import json
from pathlib import Path

BENCH = Path(__file__).resolve().parent
OLD_ROUND = "https://github.com/crisnahine/claude-code-model-router/blob/v0.2.9/docs/BENCHMARKS.md"


def header() -> str:
    book = json.loads((BENCH / "headline.json").read_text(encoding="utf-8"))  # the newest round's figures, by tools/headline.py
    s, newest, fable = book["said"], *(Path(book["hand"][name]["page"]).name for name in ("round", "fable"))
    return "\n".join([
        "# Benchmarks", "",
        f"**The newest result for single requests, of {s['month']}: Model Router won against {s['opus']} alone.** With its option `session_routing` at {s['setting']}, a task cost {s['saved']} on average (95% range {s['saved_range']}), and all {s['tasks']} tasks together {s['saved_all']} in dollars. It solved {s['solved']} runs, and Opus alone {s['solved_opus']}. Plain {s['sonnet']} cost {s['sonnet_saved']} and solved {s['solved_sonnet']}. Against plain Sonnet the work cost {s['over_sonnet']} per task with Model Router, and {s['over_sonnet_all']} in dollars. It solved {s['router_to_sonnet_apart']} (95% range {s['router_to_sonnet_apart_range']}). By the same rule plain Sonnet would have won against Opus too, at a lower price. {s['ran']} [Read the benchmark on {s['opus']}]({newest}). "
        "By the longer round that this page describes below, this version has not been measured yet.", "",
        "By default the option is at `auto`. That sorts prompts the same way, but only in [an Opus 5.6 session at `medium` effort or below where nothing names a model](GUIDE.md#session-routing), and not in `claude -p`. **Where the option doesn't act we claim no saving in an Opus session**: our rounds without it proved none there.", "",
        f"**In a {s['fable']} session work with agents cost {s['agents_fable']} with no option changed.** Model Router won that round, of {s['agents_month']}, by a rule fixed before the first paid run. It ran {s['agents_of']} tasks that a command starting agents set off, at `medium` effort, with and without Model Router, in a Fable 5.2 and in an Opus 5.6 session. In the Fable 5.2 session a task cost {s['agents_fable']} on average with Model Router (95% range {s['agents_fable_range']}). In the Opus 5.6 session it cost {s['agents_opus']} ({s['agents_opus_range']}), but in dollars that isn't proven ({s['agents_opus_usd_range']} a task), so we claim no saving there. Each side solved {s['agents_fable_solved']} of {s['agents_every']} tasks, one run each, so these tasks can't show a loss of quality. One of them, a hard one, isn't in the cost. The tasks don't show that you need Fable, since plain Opus 5.6 solved them too, for {s['agents_plain_opus_bill']}, against {s['agents_fable_bill']} on Fable with Model Router. Before the round we had read sessions on these tasks, and then changed the plugin's guide for Claude in one line. So the round doesn't tell what it saves on other work. [Read this before you quote it](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md#before-you-quote-this).", "",
        f"**An earlier version had won the same tasks in a {s['fable']} session.** In {s['fable_month']} it took off {s['fable_medium'].split()[0]} a task at medium effort and "
        f"{s['fable_xhigh'].split()[0]} at `xhigh`. With it at `xhigh` the work cost {s['fable_cross']} as much as without it at medium (95% range {s['fable_cross_range']}), and a plain {s['opus']} "
        "session solved the same tasks for less. In the table it counts with the first run of each task, and three tasks ran twice more. Of the 6 repeats on each side, 3 failed without Model Router and none with it. "
        "[Read this before you quote it](" + fable + "#before-you-quote-this).", "",
        "| What was compared | Verdict | Cost | Solved |",
        "| :- | :- | :- | :- |",
        "| [The settings, 30 December 2026](BENCHMARK_SETTINGS_2026-12.md): `prompt_effort` at `on`, then with two levels, against `off`, in conversations of six prompts in an Opus 5.6 session at `xhigh` | "
        f"**Better**, by a rule fixed first | **{s['settings_talk']}** per conversation (98.3% range {s['settings_talk_range']}) | 48 of 48 prompts, against 48 |",
        f"| The same round: `session_routing` at `always` against `auto`, in these conversations | Undecided | {s['settings_talk_always']} per conversation, not proven | 48 of 48, against 48 |",
        "| The same round: `prompt_effort` at `on`, then with two levels, on 14 tasks that look ordinary and need care | Quality holds, by a rule fixed first | 28% less per task | 111 of 112 by either fair reading of two tasks, against 112. As the checks were: 107, against 104 |",
        f"| [{s['opus']}, {s['date']}]({newest}): {s['tasks']} requests in an {s['opus']} session, with the option at {s['setting']} and without the plugin | "
        f"**Won**, by a rule fixed first | **{s['saved']}** per task, {s['saved_all']} in all | {s['solved']}, against {s['solved_opus']} |",
        f"| The same round: plain {s['sonnet']} against {s['opus']}, both without the plugin | Would have won too | {s['sonnet_saved']} per task, "
        f"{s['sonnet_all']} in all | {s['solved_sonnet']} of {s['runs']}, against {s['solved_opus']} |",
        "| [Opus 5.6, 26 December 2026](BENCHMARK_OPUS_5.6_2026-12-26.md): 40 everyday requests in an Opus 5.6 session, with the option at `auto` on an earlier build, and without the plugin | "
        "**Won**, by a rule fixed first | **22% less** per task, 14% less in all | 233 of 240, against 237 |",
        "| The same round: plain Sonnet 5.6 against Opus 5.6, both without the plugin | Would have won too | 47% less per task, "
        "46% less in all | 234 of 240, against 237 |",
        "| [Opus 5.6, work with agents](BENCHMARK_0.3.1.md): 21 long tasks that start agents, as installed, at medium effort | No proven difference | 6% less per task over 20 of them, "
        "not proven | 21 of 21, against 21 |",
        "| The same round: these tasks at `xhigh` | No proven difference | 20% less per task over 20 of them, but more dollars in all | 20 of 21, against 21 |",
        f"| [{s['fable']}, work with agents]({fable}): the same tasks in a {s['fable']} session, at medium effort | **Costs less**, by a rule fixed first | "
        f"**{s['fable_medium']}** per task over {s['fable_tasks']} of them ({s['fable_medium_range']}) | {s['fable_medium_solved']}, against {s['fable_medium_plain_solved']} |",
        f"| The same round: these tasks at `xhigh` | **Costs less** | **{s['fable_xhigh']}** per task over {s['fable_tasks']} of them ({s['fable_xhigh_range']}) | {s['fable_xhigh_solved']}, against {s['fable_xhigh_plain_solved']}, where two runs were ended for their price |",
        f"| [Fable 5.2 and Opus 5.6, work with agents, December 2026](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md): the same tasks with a newer build, in a Fable 5.2 session at medium effort | **Won**, by a rule fixed first: costs less | **{s['agents_fable']}** per task over {s['agents_of']} of them ({s['agents_fable_range']}) | {s['agents_fable_solved']} of {s['agents_every']}, against {s['agents_fable_plain_solved']} |",
        f"| The same round: in an Opus 5.6 session | No proven difference in dollars | {s['agents_opus']} per task over {s['agents_of']} of them ({s['agents_opus_range']}) | {s['agents_opus_solved']} of {s['agents_every']}, against {s['agents_opus_plain_solved']} |",
        f"| [0.2.9]({OLD_ROUND}): the last full round, on a version that chose models by other rules. At least 9 of its 24 checks could fail a right "
        "answer | No difference shown | No difference shown | 93 of 96, against 92 |",
        "| [Late answers](LATE_ANSWERS.md): Sonnet against Opus late in two long sessions, without the plugin | Passed | Not its question | 20 of 20, against 20 |"])
