<h1 align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg"><img src="docs/assets/logo-light.svg" width="360" alt="Model Router"></picture></h1>

<p align="center"><b>Opus for the hard work. Sonnet for the rest. No typing <code>/model</code> all day.</b></p>

Model Router is a free Claude Code plugin that switches models for you. On Opus 5.6 at `medium` effort (how much Claude thinks), Claude Code's default on [most accounts](docs/GUIDE.md#session-routing), ordinary requests run on Sonnet, which costs half as much per token.

**1. Install it** in Claude Code, in a terminal or VS Code:

```text
/plugin install model-router --marketplace crisnahine/claude-code-model-router
```

In a terminal, if you paste it, press `y`, then Enter on **Install for you**. VS Code asks the same two things. If the install ends by asking for `/reload-plugins`, run that. In the desktop app you [install it another way](docs/GUIDE.md#install-update-and-uninstall).

**2. Nothing to set if you never changed Claude Code's default** and it is Opus 5.6 at `medium` effort ([not on every account](docs/GUIDE.md#session-routing)). If you saved a model or an effort above `medium`, or have another default, set `session_routing` to `always` in `/config`: type its name in the search there ([VS Code, desktop app](docs/GUIDE.md#configuration)).

**3. See it work.** Type `/clear`, since a conversation that already had an answer keeps your model. Then ask for something ordinary, such as "List every TODO in this project." A line in the chat says: "This conversation runs on Sonnet: ordinary work." If none comes, `/model-router` says why.

Your conversation never runs on a stronger model than your session's own. A session is one run of Claude Code. With `session_routing` at `off` your own conversations stay on your session's model.

**In an Opus session Sonnet also chooses the effort of each prompt:** `medium`, `high` or `xhigh`. That is `prompt_effort`, on by default. In a session at `medium`, a prompt that gets more [costs you more](docs/GUIDE.md#effort-for-each-prompt). Set it to `off` in `/config` to keep every prompt at your session's effort.

**It won our benchmark of <!--f month-->December 2026<!--/f--> against <!--f opus-->Opus 5.6<!--/f--> alone**, run by `claude -p` (one request, no chat) in a sandbox at <!--f effort-->medium<!--/f--> effort. With `session_routing` at <!--f setting-->`always`<!--/f-->, a task cost **<!--f saved-->25% less<!--/f-->** on average (geometric mean), and all <!--f tasks-->48<!--/f--> together <!--f saved_all-->16% less<!--/f-->. It solved <!--f solved-->184 of 192<!--/f--> runs, Opus alone <!--f solved_opus-->184<!--/f-->. Plain <!--f sonnet-->Sonnet 5.6<!--/f--> cost <!--f sonnet_saved-->44% less<!--/f--> and solved <!--f solved_sonnet-->181<!--/f-->: [why not use that?](#why-not-just-use-sonnet)

<!--block chart-saving-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-OPUS_5.6-saving-dark.svg">
    <img src="docs/assets/bench-OPUS_5.6-saving-light.svg" width="560" alt="With Model Router and session_routing at always, a task cost 25% less on average than on Opus 5.6 alone (95% range 18% to 31%). By kind of work, in dollars at list price. Mostly went to Sonnet: answers from files 38% less, changes and tests 20% less, builds 14% less. Mostly stayed on Opus: reviews 9% less, faults to find 7% less. All 48 tasks together: 16% less. Solved, of 192 runs: Opus alone 184, Model Router 184. Plain Sonnet 5.6 cost 44% less per task and solved 181. 48 tasks, 4 runs each, Claude Code 2.1.358, medium effort.">
  </picture>
</p>

<!--/block-->

**What "won" means.** The same tasks ran with the plugin and on Opus alone. By [a rule fixed before the first paid run][rule], the plugin must cost less, on the average task and in dollars. It may solve fewer runs, if chance could explain the gap. Even counted with bad luck, the gap may be no more than <!--f allowed-->10 in 100<!--/f--> runs. With bad luck it solves <!--f worse-->2.9 in 100<!--/f--> fewer than Opus alone, which the rule allows.

**Two ways to count.** The first figure, <!--f saved-->25% less<!--/f-->, counts each task the same. The second, <!--f saved_all-->16% less<!--/f-->, adds up the dollars, so a costly task counts for more. Costs are at list price, and an unsolved run is charged one more run on Opus alone. [See every task][every task], or [read this before you quote us][doubts].

The figures hold for the models named. We measure again when Claude has a new one, or we change a part that won. Model Router had won [the round before](docs/BENCHMARK_OPUS_5.6_2026-12-26.md) too, with an earlier build and on other tasks.

## What a request costs

Here are five of the <!--f tasks-->48<!--/f--> tasks. For each kind of work we took the first by name, so nobody picked the winners. The real requests are longer, <!--f words_from-->84<!--/f--> to <!--f words_to-->220<!--/f--> words, and nearly all name the pages that say what is right. The price is the cost until solved: the mean of <!--f each-->4<!--/f--> runs, where each unsolved one is charged one more run on Opus alone. <!--f requests_unsolved-->No side solved the request to build lanes, in the table below. A run of it cost $1.24 on Opus alone, $1.33 with Model Router and $0.54 on plain Sonnet.<!--/f-->

<!--block requests-->

| You ask Claude to | Opus alone | With Model Router | Plain Sonnet |
| :- | -: | :- | -: |
| Work out which lab samples a recall touches | $0.44 | **$0.29** mostly on Sonnet | $0.25 |
| Send dock stations one command at a time | $0.77 | $0.78 on Opus | $0.45 |
| Build lanes, so one slow service blocks nobody | $2.48 | $2.57 on Opus | $1.78 |
| Review a change that lets lab results out | $0.46 | **$0.41** mostly on Opus | $0.26 |
| Find why some attendance certificates are wrong | $0.51 | **$0.43** half on Sonnet | $0.30 |

<!--/block-->

These five together cost <!--f requests_saved-->4% less<!--/f-->. Your mix of work decides what it comes to for you.

## Why it won

<!--block chart-bill-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-OPUS_5.6-bill-dark.svg">
    <img src="docs/assets/bench-OPUS_5.6-bill-light.svg" width="560" alt="What all 48 tasks cost until solved, at list price. Opus 5.6 alone: $32.03, 184 of 192 runs solved. With Model Router: $26.89, 16% less, 184 solved. The part that it sent to Sonnet fell from $13.02 to $7.84, and the part that stayed on Opus went from $19.01 to $19.05. Plain Sonnet 5.6: $18.77, 41% less, 181 solved. Per task, on average, Model Router cost 25% less and plain Sonnet 44% less.">
  </picture>
</p>

<!--/block-->

- **Sonnet costs half as much per token**, by Anthropic's [list prices](bench/prices.json).
- **Most of these tasks came out right on either.** In <!--f all_solved-->42 of the 48<!--/f--> every run was solved in all three kinds of session. Of the <!--f gone_runs-->106<!--/f--> runs that left Opus <!--f gone_solved-->104<!--/f--> were solved. Opus alone solved <!--f gone_opus-->105<!--/f--> in the same rounds.
- **It sorts before it runs.** Sonnet first sorts your prompt, in a short request of its own. Changes you describe, faults that show themselves, reviews that only say what is wrong, and answers from files or logs go to Sonnet. In this round <!--f reviews_stayed-->16 of 24<!--/f--> review runs stayed on Opus. A single look or command goes to Haiku. Security, access rights and shared state stay on Opus, also in a review. So do causes nobody has found, and a review that also mends what it finds. In doubt between two, the stronger one gets it. <!--f ran-->The measured build sorted prompts as this version does. `auto` sorts the same way where it acts.<!--/f-->

## If your session runs on Fable

**Work with agents cost <!--f agents_fable-->50% less<!--/f--> there, with no option changed.** Agents are helpers that Claude starts for parts of the work. Without the plugin they ran on Fable too, and with it on Opus and Sonnet. The round of <!--f agents_month-->December 2026<!--/f--> had <!--f agents_of-->20<!--/f--> tasks at `medium` effort, each set off by a command that starts agents:

| Your session | A task with Model Router, on average | All <!--f agents_of-->20<!--/f--> tasks | Solved, one run each |
| :- | :- | :- | :- |
| Fable 5.2 | **<!--f agents_fable-->50% less<!--/f-->** (95% range <!--f agents_fable_range-->43% to 56%<!--/f-->) | <!--f agents_fable_bill-->$49.21<!--/f-->, without it <!--f agents_plain_fable_bill-->$107.81<!--/f--> | <!--f agents_fable_solved-->21<!--/f--> of <!--f agents_every-->21<!--/f-->, without it <!--f agents_fable_plain_solved-->21<!--/f--> |
| Opus 5.6 | <!--f agents_opus-->13% less<!--/f--> (<!--f agents_opus_range-->2% to 23%<!--/f-->), not proven in dollars | <!--f agents_opus_bill-->$42.48<!--/f-->, without it <!--f agents_plain_opus_bill-->$45.89<!--/f--> | <!--f agents_opus_solved-->21<!--/f--> of <!--f agents_every-->21<!--/f-->, without it <!--f agents_opus_plain_solved-->21<!--/f--> |

By a rule fixed before the first paid run that is a win: it cost less in the Fable session, and in neither session was it shown to cost more or to solve fewer tasks. Each side solved all of its tasks, so these can't show a loss of quality. One of them, a hard one, isn't in the cost. In an Opus session we claim no saving for this part.

What speaks against it:

- **The tasks don't show that you need Fable.** Plain Opus 5.6 solved them too, for <!--f agents_plain_opus_bill-->$45.89<!--/f-->.
- **The plugin had met these tasks.** Before the round we had read sessions on these tasks, and then changed the plugin's guide for Claude in one line. So the round doesn't tell what it saves on other work.
- **`xhigh` with the plugin is no saving against plain `medium`.** In [the earlier round on Fable](docs/BENCHMARK_FABLE_5.2.md), with an earlier version, a task cost <!--f fable_medium-->44% less<!--/f--> at `medium` and <!--f fable_xhigh-->70% less<!--/f--> at `xhigh`, each against the same effort without the plugin. But with it at `xhigh` the work cost <!--f fable_cross-->1.01 times<!--/f--> as much as without it at `medium` (95% range <!--f fable_cross_range-->0.85 to 1.21<!--/f-->).

[Read this before you quote it](docs/BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md#before-you-quote-this).

## What it is like to use

- **You type as before.** No command, no model to pick.
- **You see when it leaves your model.** A line in the chat says so, and the status line then names the new one. Until such a line comes, your session's own model answers. `/model-router` says which one it is now.
- **You have the last word.** Write "Use opus for this." in a prompt to get a stronger model. Or pick a model with `/model`. Your pick stands for that session, until you type `/model-router on`. In an app, choosing the model that your session already has [is no pick](docs/GUIDE.md#what-comes-before-session-routing). With `always`, a new session sorts your prompts again. In a terminal, `Enter` in the `/model` list and `/model <name>` also save your pick for new sessions. `auto` leaves such sessions alone, until you choose **Default** in that list. Press `s` in that list to switch for this session only.
- **It can be on in two ways.** `auto` acts only in an Opus 5.6 session at `medium` effort or below, where nothing names a model, and not in `claude -p`. `always` acts in [nearly every session](docs/GUIDE.md#session-routing), unless you pick a model for it. In a Sonnet session hard work then stays on Sonnet, and in a Fable session it goes to Opus.
- **A higher effort stays with your own model.** With `session_routing` at `always` in a session at `xhigh`, ordinary work runs on Sonnet at Sonnet's own effort: `medium`, or the level you saved for it.
- **In the desktop app** a model that you chose before the first prompt doesn't count as picked, since the app doesn't tell the plugin of it. Name it in that prompt: "Use fable for this."
- **If the sorting fails,** your session's own model does the work.

## Why not just use Sonnet?

| Your work | What to use |
| :- | :- |
| Small and hard requests, mixed | **Model Router.** Hard work gets Opus, and you don't sort by hand |
| Nearly all ordinary | `/model sonnet`, and no plugin. It was the cheapest here |
| Nearly all hard | Opus alone. The plugin saves nothing on work that stays there |

Claude Code has `/model opusplan` built in: Opus in plan mode, Sonnet outside it. That fits if you plan all hard work first. Model Router goes by what you ask for, so hard work gets Opus without plan mode too. We haven't measured one against the other.

<!--block sides-->

| 48 tasks, 4 runs each | Opus 5.6 alone | With Model Router | Plain Sonnet 5.6 |
| :- | :- | :- | :- |
| Cost of a task, on average | - | **25% less** | 44% less |
| Cost of all 48 tasks | $32.03 | $26.89, 16% less | $18.77, 41% less |
| Runs solved, of 192 | 184 | 184 | 181 |
| Time a task took, on average | - | 1.09 times as long | 1.22 times as long |

<!--/block-->

Against plain Sonnet the work cost <!--f over_sonnet-->34% more<!--/f--> per task with Model Router, and <!--f over_sonnet_all-->43% more<!--/f--> in dollars. It solved <!--f router_to_sonnet_apart-->1.6 runs in 100 more<!--/f--> (95% range <!--f router_to_sonnet_apart_range-->1.9 in 100 fewer to 5.1 in 100 more<!--/f-->).

**We haven't proven that Opus on the hard work is worth that.** Neither solved provably more. Of the <!--f stayed_runs-->86<!--/f--> runs that stayed on Opus <!--f stayed_solved-->80<!--/f--> were solved. Plain Sonnet solved <!--f stayed_sonnet-->76<!--/f--> in the same rounds. By the same rule plain Sonnet would have won against Opus too, at a lower price.

## What it costs

- **The plugin** is free. Claude bills your plan or API account as before.
- **Sorting** a prompt costs about <!--f sort_usd-->a quarter of a cent<!--/f--> and <!--f sort_time-->most of a second<!--/f-->. The dollars above include it.
- **Time.** A task took <!--f time-->1.09 times<!--/f--> as long as on Opus alone, on average.
- **On a plan** such as Pro or Max you pay the same as before. There your usage limits count, and we haven't measured whether they last longer.
- **Some answers.** In <!--f only_opus-->3 of 192<!--/f--> pairs of runs, Opus alone solved the task and Model Router didn't. In <!--f only_router-->3<!--/f--> it was the other way round.

## What it doesn't do

- **It saves nothing on work that stays on Opus.** In the benchmark the <!--f never-->18<!--/f--> tasks that always stayed there cost <!--f never_more-->1% more<!--/f--> on average.
- **It saves less in a long, mixed conversation, or nothing, and [can cost a little more](docs/GUIDE.md#session-routing).** The first hard prompt moves it to Opus, which pays for the whole text again. It stays there until `/clear` or a compaction, so clear between jobs. At `xhigh`, eight conversations of six prompts cost <!--f settings_talk_always_times-->0.87 times<!--/f--> as much with `always`, [which isn't proven](docs/BENCHMARK_SETTINGS_2026-12.md#conversations). We haven't measured longer ones with the plugin. In a test without it, Sonnet solved <!--f late-->20 of 20<!--/f--> ordinary prompts late in two long ones, [as Opus did](docs/LATE_ANSWERS.md). But 20 runs of ten tasks are few: it could still fail one in seven, or more.
- **It can sort wrongly**, and it doesn't check the answers.
- **A repository's settings can turn it off.** The plugin can't see that, so it can't warn you. [SECURITY.md](docs/SECURITY.md#known-ways-past-a-limit) lists every known way past a limit.

Where `session_routing` or `prompt_effort` acts, your prompts go to Sonnet at your own provider to be sorted, with the end of Claude's last answer, and nowhere else. The plugin opens no connection of its own and stores no prompt. [What it does keep](docs/SECURITY.md#what-it-stores) stays on your machine.

## It routes agents too

When nothing names a model for an agent, it runs on your session's, in an Opus session even for a file search. Model Router changes that as installed. In an Opus session we [claim no saving](docs/BENCHMARKS.md) for it. [On Fable](#if-your-session-runs-on-fable) the work cost less.

- **Claude picks by a short guide.** Haiku finds things, Sonnet works to a clear brief, and the rest stays on your model, or goes to Opus in a Fable session.
- **Your limits hold.** You set the strongest and the weakest model that an agent may run on.
- **A second try gets more:** your session's model, more effort, or a stronger model that you allow.
- **Five agents come with it.** `scout` and `verifier` run on Haiku, `implementer` on Sonnet, and `architect` and `reviewer` on Opus.

A [pane beside the chat](docs/GUIDE.md#the-routing-pane) shows each agent, the model it ran on, why, and what it cost. It opens with each session, and in a narrow terminal with the button above the prompt. Its **look** button goes through [five pictures](docs/GUIDE.md#the-looks).

## Change it, or turn it off

| To | Do this |
| :- | :- |
| Keep agents off costly models | Set `max_tier` in `/config`, for example to `sonnet` |
| Keep agents off Haiku | Set `min_tier` to `sonnet` |
| Have the effort of each prompt chosen for you, all on Opus | Set `session_routing` to `off`, and leave `prompt_effort` at `on`. Against a session all at `xhigh`, conversations cost <!--f settings_talk-->25% less<!--/f--> in [our benchmark](docs/BENCHMARK_SETTINGS_2026-12.md), which ran an earlier build with two levels. [Three levels weren't measured](docs/GUIDE.md#effort-for-each-prompt) |
| Keep every prompt at your session's effort | Set `prompt_effort` to `off` |
| See what your agents cost and, with `session_routing` on, which models answered you | `/model-router usage` |
| Turn all of it off until the next `/clear` or session | `/model-router off` |
| Leave your own conversations alone | Set `session_routing` and `prompt_effort` to `off` |
| Turn all of it off for good | Set `routing_mode` to `off` |
| Remove it | In your shell: `claude plugin uninstall model-router@claude-code-model-router`. If you turned it on for single projects, [one more command](docs/GUIDE.md#install-update-and-uninstall) |

[The benchmark of the settings](docs/BENCHMARK_SETTINGS_2026-12.md#which-settings-to-choose) says which ones to choose for quality, or for cost. The guide has [every option](docs/GUIDE.md#options), [every command](docs/GUIDE.md#commands) and [what to do about a surprise](docs/GUIDE.md#fix-a-surprise).

## Check the benchmark yourself

```bash
git clone https://github.com/crisnahine/claude-code-model-router
cd claude-code-model-router
python3 bench/always/recount.py
```

It counts all <!--f all_runs-->576<!--/f--> runs again by the same rule, and makes no paid call. [The round's folder][round] has the rule, every run, and each task with its check.

Two reasons for doubt: we measured our own plugin, and Claude wrote the tasks. The rule has <!--f rule_stood-->[stood on GitHub](https://github.com/crisnahine/claude-code-model-router/pull/55#issuecomment-8121496116) since 13:31 UTC on 27 December<!--/f-->. Only our word says that no paid run had begun by then.

## Requirements

- Claude Code 2.1.355 or later. `claude --version` shows yours, and `claude update` updates it. [Older ones](docs/FAQ.md#what-happens-on-an-older-claude-code) refuse it or aren't supported.
- `sh` on your `PATH`. macOS and Linux have it. On Windows, Git for Windows brings it, and [one more step](docs/GUIDE.md#install-update-and-uninstall) may be needed.
- Mods, which are plugin code that runs inside Claude Code. Where your organization blocks them, `session_routing` and `prompt_effort` do nothing, [less works](docs/GUIDE.md#where-mods-are-blocked), and you need Node.js 18 or later.

This version was checked on 2.1.358, the newest Claude Code in the terminal, VS Code and the desktop app when the checks began. CI also checks it on 2.1.355.

## More

[Guide](docs/GUIDE.md) · [Questions](docs/FAQ.md) · [Security](docs/SECURITY.md) · [Strategy](docs/STRATEGY.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Every page](docs/README.md)

Found a bug, or have a question? Open a [GitHub issue](https://github.com/crisnahine/claude-code-model-router/issues).

<p>
  <a href="CHANGELOG.md"><img src="docs/assets/badge-version.svg" height="24" alt="version 0.4.1"></a>
  <a href="#requirements"><img src="docs/assets/badge-claude-code.svg" height="24" alt="Claude Code 2.1.355 or later"></a>
  <a href="LICENSE"><img src="docs/assets/badge-license.svg" height="24" alt="license: Apache-2.0"></a>
</p>

Apache-2.0, see [LICENSE](LICENSE). An independent project, not made or endorsed by Anthropic.

<!--block links-->

[bench]: docs/BENCHMARK_OPUS_5.6.md
[every task]: docs/BENCHMARK_OPUS_5.6.md#every-task
[doubts]: docs/BENCHMARK_OPUS_5.6.md#before-you-quote-this
[rule]: bench/always/RULES.md
[round]: bench/always

<!--/block-->
