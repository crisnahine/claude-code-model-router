<h1 align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg"><img src="docs/assets/logo-light.svg" width="360" alt="Model Router"></picture></h1>

<p align="center"><b>Opus for the hard work. Sonnet for the rest. No typing <code>/model</code> all day.</b></p>

Model Router is a free Claude Code plugin. With one option on, ordinary requests in an Opus session run on Sonnet, which costs half as much per token.

**It won our benchmark of <!--f month-->December 2026<!--/f--> against <!--f opus-->Opus 5.6<!--/f--> alone**, run by `claude -p` in a sandbox at <!--f effort-->medium<!--/f--> effort. With `session_routing` at <!--f setting-->`auto`<!--/f-->, a task cost **<!--f saved-->22% less<!--/f-->** on average (geometric mean), and all <!--f tasks-->40<!--/f--> together <!--f saved_all-->14% less<!--/f-->. It solved <!--f solved-->233 of 240<!--/f--> runs, Opus alone <!--f solved_opus-->237<!--/f-->. Plain <!--f sonnet-->Sonnet 5.6<!--/f--> cost <!--f sonnet_saved-->47% less<!--/f--> and solved <!--f solved_sonnet-->234<!--/f-->: [why not use that?](#why-not-just-use-sonnet)

**Install it** in Claude Code, in a terminal or VS Code:

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

**Then turn on `session_routing`** in `/config` ([VS Code, desktop app](docs/GUIDE.md#configuration)). Set it to `auto` if you never changed Claude Code's default, Opus 5.6 at `medium` effort. Set it to `always` if you saved a model or an effort, or have another default. Neither goes above your session's own model. Sonnet works at its own effort, also where yours is higher. Then type `/clear`, or start a new session. The option is a prototype.

<!--block chart-saving-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-OPUS_5.6_2026-12-26-saving-dark.svg">
    <img src="docs/assets/bench-OPUS_5.6_2026-12-26-saving-light.svg" width="560" alt="With Model Router and session_routing at auto, a task cost 22% less on average than on Opus 5.6 alone (95% range 14% to 29%). By kind of work, in dollars at list price. Mostly went to Sonnet: data or logs 49% less, docs or config 42% less, questions from files 34% less, small changes 29% less, small bugs 28% less, questions about code 27% less, larger builds 15% less. Stayed on Opus: hard faults 2% more, reviews 4% more, tests or tidying 4% more. All 40 tasks together: 14% less. Solved, of 240 runs: Opus alone 237, Model Router 233. Plain Sonnet 5.6 cost 47% less per task and solved 234. 40 tasks, 6 runs each, Claude Code 2.1.358, medium effort.">
  </picture>
</p>

<!--/block-->

**What "won" means.** The same tasks ran with the plugin and on Opus alone. By [a rule fixed before the first paid run][rule], the plugin must cost less. It may solve fewer runs, but at most <!--f allowed-->10 in 100<!--/f--> fewer. It solved <!--f fewer-->4 runs<!--/f--> fewer than Opus alone, <!--f solved-->233 of 240<!--/f--> against <!--f solved_opus-->237<!--/f-->. With bad luck it could be up to <!--f worse-->4.3 in 100<!--/f--> fewer, which the rule allows.

**Two ways to count.** For <!--f saved-->22% less<!--/f--> each task weighs the same. [The ordinary mean and the middle task saved less](docs/BENCHMARK_OPUS_5.6_2026-12-26.md#each-condition-of-the-rule). The <!--f saved_all-->14% less<!--/f--> adds up the dollars, and the dearer tasks mostly stayed on Opus. Costs are at list price, and an unsolved run is charged one more run on Opus alone. [See every task][every task], or [read this before you quote us][doubts].

The figures hold for the models named. We measure again when Claude has a new one, or we change a part that won.

## What a request costs

Ten of the <!--f tasks-->40<!--/f--> tasks, the first of each kind by name, so nobody picked the winners. The real requests are longer, <!--f words_from-->73<!--/f--> to <!--f words_to-->180<!--/f--> words, and name the pages that say what is right. The price is the mean of <!--f each-->6<!--/f--> runs:

<!--block requests-->

| You ask Claude to | Opus alone | With Model Router | Plain Sonnet |
| :- | -: | :- | -: |
| Work out the board's figures for the quarter | $0.46 | **$0.25** on Sonnet | $0.22 |
| Bring three services' CI in line with a policy | $0.41 | **$0.22** on Sonnet | $0.21 |
| List every call that a library upgrade breaks | $0.53 | **$0.28** on Sonnet | $0.29 |
| Add an option `--columns` to the export | $0.40 | **$0.20** on Sonnet | $0.21 |
| Fix the crash on an empty upload | $0.37 | **$0.20** on Sonnet | $0.19 |
| Say what customers get when payments hang | $0.44 | **$0.36** mostly on Opus | $0.23 |
| Add an audit trail to five services | $1.30 | $1.28 on Opus | $0.64 |
| Find why some invoices are wrong by cents | $0.90 | $0.90 on Opus | $0.56 |
| Review the new configuration loader | $0.57 | $0.65 on Opus | $0.30 |
| Turn four copies of a helper into one | $0.53 | $0.59 on Opus | $0.29 |

<!--/block-->

These ten together cost <!--f requests_saved-->17% less<!--/f-->. Your mix of work decides what you save.

## Why it won

<!--block chart-bill-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-OPUS_5.6_2026-12-26-bill-dark.svg">
    <img src="docs/assets/bench-OPUS_5.6_2026-12-26-bill-light.svg" width="560" alt="What all 40 tasks cost until solved, at list price. Opus 5.6 alone: $30.64, 237 of 240 runs solved. With Model Router: $26.40, 14% less, 233 solved. The part that it sent to Sonnet fell from $12.48 to $7.77, and the part that stayed on Opus went from $18.16 to $18.63. Plain Sonnet 5.6: $16.66, 46% less, 234 solved. Per task, on average, Model Router cost 22% less and plain Sonnet 47% less.">
  </picture>
</p>

<!--/block-->

- **Sonnet costs half as much per token**, by Anthropic's [list prices](bench/prices.json).
- **Most of these tasks came out right on either.** In <!--f all_solved-->36 of the 40<!--/f--> every run was solved in all three kinds of session. Of the <!--f gone_runs-->114<!--/f--> runs that went to Sonnet <!--f gone_solved-->108<!--/f--> were solved. Opus alone solved <!--f gone_opus-->112<!--/f--> in the same rounds.
- **It sorts before it runs.** Sonnet first sorts your prompt, in a short request of its own. Changes you describe, faults that show themselves, reviews that only say what is wrong, and answers from files or logs go to Sonnet. A single look or command goes to Haiku. Security, access rights and shared state stay on Opus, also in a review. So do causes nobody has found, and a review that also mends what it finds. In doubt between two, the stronger one gets it. <!--f ran-->What ran was an earlier version of the plugin. It left all reviews on Opus, and `auto` still acted in `claude -p`.<!--/f-->

## If your session runs on Fable

**Work with agents cost less there, without any option on.** Agents are helpers that Claude starts for parts of the work. Without the plugin they ran on Fable too, at the session's effort, and with it on Opus and Sonnet at `medium`. We measured an earlier version of the plugin in a <!--f fable-->Fable 5.2<!--/f--> session in <!--f fable_month-->December 2026<!--/f-->, on <!--f fable_tasks-->20<!--/f--> tasks, each set off by a command that starts agents. With Model Router a task cost **<!--f fable_medium-->44% less<!--/f-->** on average at `medium` effort (95% range <!--f fable_medium_range-->34% to 52%<!--/f-->), and **<!--f fable_xhigh-->70% less<!--/f-->** at `xhigh` (<!--f fable_xhigh_range-->63% to 75%<!--/f-->).

Two things speak against it:

- **`xhigh` with the plugin is no saving against plain `medium`.** With Model Router at `xhigh` the work cost <!--f fable_cross-->1.01 times<!--/f--> as much as without it at `medium` (95% range <!--f fable_cross_range-->0.85 to 1.21<!--/f-->).
- **The tasks don't show that you need Fable.** A plain <!--f opus-->Opus 5.6<!--/f--> session solved the same ones for less: <!--f fable_medium_opus_bill-->$47.93<!--/f--> at `medium` and <!--f fable_xhigh_opus_bill-->$83.82<!--/f--> at `xhigh`, against <!--f fable_medium_bill-->$61.58<!--/f--> and <!--f fable_xhigh_bill-->$116.63<!--/f--> on Fable with Model Router.

[Read this before you quote it](docs/BENCHMARK_FABLE_5.2.md#before-you-quote-this).

## What it is like to use

- **You type as before.** No command, no model to pick.
- **You see when it leaves your model.** A line in the chat says: "This conversation runs on Sonnet: ordinary work." The status line then names the model too. Until such a line comes, your session's own model answers. `/model-router` says which one it is now.
- **You have the last word.** Write "Use opus for this." in a prompt to get a stronger model. Or pick a model with `/model`. Your pick stands for that session, until you type `/model-router on`. In an app, choosing the model that your session already has [is no pick](docs/GUIDE.md#what-comes-before-session-routing). With `always`, a new session sorts your prompts again. In a terminal `/model` also saves your pick for new sessions, and `auto` leaves those alone until you choose the default there.
- **It can be on in two ways.** `auto` acts only in an Opus 5.6 session at `medium` effort or below, where nothing names a model, and not in `claude -p`. `always` acts in [nearly every session](docs/GUIDE.md#session-routing), unless you pick a model for it. In a Sonnet session hard work then stays on Sonnet, and in a Fable session it goes to Opus.
- **A higher effort stays with your own model.** In a session at `xhigh`, ordinary work runs on Sonnet at Sonnet's own effort: `medium`, or the level you saved for it.
- **In the desktop app** a model that you chose before the first prompt is no pick, since the app doesn't tell the plugin of it. Name it in that prompt: "Use fable for this."
- **If the sorting fails,** your session's own model does the work.

## Why not just use Sonnet?

| Your work | What to use |
| :- | :- |
| Small and hard requests, mixed | **Model Router.** Hard work gets Opus, and you don't sort by hand |
| Nearly all ordinary | `/model sonnet`, and no plugin. It was the cheapest here |
| Nearly all hard | Opus alone. The plugin saves nothing on work that stays there |

Claude Code has `/model opusplan` built in: Opus in plan mode, Sonnet outside it. That fits if you plan all hard work first. Model Router goes by what you ask for, so hard work gets Opus without plan mode too. We haven't measured one against the other.

<!--block sides-->

| 40 tasks, 6 runs each | Opus 5.6 alone | With Model Router | Plain Sonnet 5.6 |
| :- | :- | :- | :- |
| Cost of a task, on average | - | **22% less** | 47% less |
| Cost of all 40 tasks | $30.64 | $26.40, 14% less | $16.66, 46% less |
| Runs solved, of 240 | 237 | 233 | 234 |
| Time a task took, on average | - | 1.14 times as long | 1.17 times as long |

<!--/block-->

Against plain Sonnet the work cost <!--f over_sonnet-->48% more<!--/f--> per task with Model Router, and <!--f over_sonnet_all-->58% more<!--/f--> in dollars.

**We haven't proven that Opus on the hard work is worth that.** Of the <!--f stayed_runs-->126<!--/f--> runs that stayed on Opus <!--f stayed_solved-->125<!--/f--> were solved. Plain Sonnet solved <!--f stayed_sonnet-->124<!--/f--> in the same rounds, at about half the cost. By our rule it would have won against Opus too, and by more.

## What it costs

- **The plugin** is free. Claude bills your plan or API account as before.
- **Sorting** a prompt costs about <!--f sort_usd-->a fifth of a cent<!--/f--> and <!--f sort_time-->most of a second<!--/f-->. The dollars above include it.
- **Time.** A task took <!--f time-->1.14 times<!--/f--> as long as on Opus, on a busy machine.
- **On a plan** such as Pro or Max you pay the same as before. There your usage limits count, and we haven't measured whether they last longer.
- **Some answers.** In <!--f only_opus-->4 of 240<!--/f--> pairs of runs, Opus alone solved the task and Model Router didn't. In <!--f only_opus_worst-->3<!--/f--> of them it was <!--f worst-->`csv-import-rules`<!--/f-->, a build that went to Sonnet. It was solved in <!--f worst_router-->1 of 6<!--/f--> runs, on Opus alone in <!--f worst_opus-->4 of 6<!--/f-->, and on plain Sonnet in <!--f worst_sonnet-->2 of 6<!--/f-->.

## What it doesn't do

- **It saves nothing on work that stays on Opus.** In the benchmark all <!--f kept_kinds-->hard faults, reviews, and tests or tidying<!--/f--> stayed there. They cost <!--f kept_more-->2% to 4% more<!--/f-->.
- **It saves less in a long, mixed conversation, or nothing, and [can cost a little more](docs/GUIDE.md#session-routing).** The first hard prompt moves it to Opus, which pays for the whole text again. It stays there until `/clear` or a compaction, so clear between jobs. We haven't measured long ones with the plugin. In a test without it, Sonnet solved <!--f late-->20 of 20<!--/f--> ordinary prompts late in two long ones, [as Opus did](docs/LATE_ANSWERS.md). But 20 runs of ten tasks are few: it could still fail one in seven, or more.
- **It can sort wrongly**, and it doesn't check the answers.
- **A repository's settings can turn it off.** The plugin can't see that, so it can't warn you. [SECURITY.md](docs/SECURITY.md#known-ways-past-a-limit) lists every known way past a limit.

With `session_routing` on, your prompts go to Sonnet at your own provider to be sorted, with the end of Claude's last answer, and nowhere else. The plugin opens no connection of its own and stores no prompt. [What it does keep](docs/SECURITY.md#what-it-stores) stays on your machine.

## It routes agents too

When nothing names a model for an agent, it runs on your session's, in an Opus session even for a file search. Model Router changes that as installed. In an Opus session we [claim no saving](docs/BENCHMARKS.md) for it. [On Fable](#if-your-session-runs-on-fable) the work cost less.

- **Claude picks by a short guide.** Haiku finds things, Sonnet works to a clear brief, and the rest stays on your model, or goes to Opus in a Fable session.
- **Your limits hold.** You set the strongest and the weakest model that an agent may run on.
- **A second try gets more:** your session's model, more effort, or a stronger model that you allow.
- **Five agents come with it.** `scout` and `verifier` run on Haiku, `implementer` on Sonnet, and `architect` and `reviewer` on Opus.

A [pane beside the chat](docs/GUIDE.md#the-routing-pane) shows each agent, the model it ran on, why, and what it cost. It opens by itself in a wide terminal, and elsewhere with `/model-router view`.

## Change it, or turn it off

| To | Do this |
| :- | :- |
| Keep agents off costly models | Set `max_tier` in `/config`, for example to `sonnet` |
| Keep agents off Haiku | Set `min_tier` to `sonnet` |
| See what your agents cost and, with `session_routing` on, which models answered you | `/model-router usage` |
| Turn all of it off for this session | `/model-router off` |
| Leave your own conversations alone | Set `session_routing` to `off` |
| Turn all of it off for good | Set `routing_mode` to `off` |
| Remove it | In your shell: `claude plugin uninstall model-router@claude-code-model-router` |

The guide has [every option](docs/GUIDE.md#options), [every command](docs/GUIDE.md#commands) and [what to do about a surprise](docs/GUIDE.md#fix-a-surprise).

## Check the benchmark yourself

```bash
git clone https://github.com/crisnahine/claude-code-model-router
cd claude-code-model-router
python3 bench/everyday/recount.py
```

It counts all <!--f all_runs-->720<!--/f--> runs again by the same rule, and makes no paid call. [The round's folder][round] has the rule, every run, and each task with its check.

Three reasons for doubt: we measured our own plugin, Claude wrote the tasks, and only our word says that the rule came first.

## Requirements

- Claude Code 2.1.355 or later. `claude --version` shows yours, and `claude update` updates it. [Older ones](docs/FAQ.md#what-happens-on-an-older-claude-code) refuse it or aren't supported.
- `sh` on your `PATH`. macOS and Linux have it. On Windows, Git for Windows brings it, and [one more step](docs/GUIDE.md#install-update-and-uninstall) may be needed.
- Mods, which are plugin code that runs inside Claude Code. Where your organization blocks them, `session_routing` does nothing, [less works](docs/GUIDE.md#where-mods-are-blocked), and you need Node.js 18 or later.

This version was checked on 2.1.358, the newest Claude Code in the terminal, VS Code and the desktop app when the checks began. CI also checks it on 2.1.355. In the desktop app you [install it another way](docs/GUIDE.md#install-update-and-uninstall).

## More

[Guide](docs/GUIDE.md) · [Questions](docs/FAQ.md) · [Security](docs/SECURITY.md) · [Strategy](docs/STRATEGY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Every page](docs/README.md)

Found a bug, or have a question? Open a [GitHub issue](https://github.com/crisnahine/claude-code-model-router/issues).

<p>
  <a href="CHANGELOG.md"><img src="docs/assets/badge-version.svg" height="24" alt="version 0.3.2"></a>
  <a href="#requirements"><img src="docs/assets/badge-claude-code.svg" height="24" alt="Claude Code 2.1.355 or later"></a>
  <a href="LICENSE"><img src="docs/assets/badge-license.svg" height="24" alt="license: Apache-2.0"></a>
</p>

Apache-2.0, see [LICENSE](LICENSE). An independent project, not made or endorsed by Anthropic.

<!--block links-->

[bench]: docs/BENCHMARK_OPUS_5.6_2026-12-26.md
[every task]: docs/BENCHMARK_OPUS_5.6_2026-12-26.md#every-task
[doubts]: docs/BENCHMARK_OPUS_5.6_2026-12-26.md#before-you-quote-this
[rule]: bench/everyday/RULES.md
[round]: bench/everyday

<!--/block-->
