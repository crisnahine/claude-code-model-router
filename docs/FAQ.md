<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="GUIDE.md">Guide</a> &nbsp;&middot;&nbsp; Next: <a href="ARCHITECTURE.md">Architecture</a></p>
<!-- End of page head. -->

# Questions about Model Router

Short answers. The [guide](GUIDE.md) has the details.

## What is Model Router?

A free, open-source plugin for Claude Code that helps choose a Claude model for each piece of work. For the agents that Claude starts, it helps Claude choose, holds that choice to your limits, and shows you what ran and why. With the option [`session_routing`](GUIDE.md#session-routing) it also picks the model of your own conversation: in an Opus session Sonnet for ordinary requests, and Opus for the hard ones. By default it does so at a terminal or in an app, where you never changed Claude Code's own default and it is Opus 5.6 at `medium` effort ([not on every account](GUIDE.md#session-routing)). It needs Claude Code 2.1.355 or later ([install it](GUIDE.md#install-update-and-uninstall)). It is an independent project by Cris Nahine, not made or endorsed by Anthropic.

## Can Claude Code switch models by itself?

By mode, but not by how hard a request is: its [docs on models](https://code.claude.com/docs/en/model-config) name no such choice. `/model opusplan` runs Opus in plan mode and Sonnet outside it. Claude Code can also go to another model when yours isn't available. Model Router adds the choice by request. With [`session_routing`](GUIDE.md#session-routing) on, a short request to Sonnet sorts your prompts by the work they ask for. Ordinary work then runs on Sonnet, and hard work stays on Opus. From there a conversation only moves up to a stronger model, until `/clear` or a compaction.

Anthropic has [a model router of its own](https://support.claude.com/en/articles/18415222), in beta for the Claude app on Enterprise plans, with a choice called "auto". It doesn't run in Claude Code, and this plugin has nothing to do with it.

## Does it pick the model, or does Claude?

For an agent Claude does, since Claude knows the work. The plugin gives it a short guide: Haiku to find single things and run checks, Sonnet to make complete lists, apply written rules and write to a clear brief (the task as Claude words it for the agent). The rest gets no model, so it runs on your session's own. In a Fable session Claude names Opus for it. The plugin never reads the brief to decide. It moves one agent by itself: the built-in Explore goes to Haiku when its call names no model ([who decides](GUIDE.md#who-decides-the-model)).

## Why did an agent run on Sonnet when I wanted Opus?

There are three usual reasons. Claude took the work for something that written rules, given files or a clear brief settle. Or the agent's own file or a rule names Sonnet. Or `max_tier` caps every agent. The line under the call says which. To get Opus, say so in your prompt, such as "Use opus for the review.", or [write a rule for the agent](GUIDE.md#override-files). Neither goes past `max_tier`: raise that one instead.

## Does it make Claude start more agents?

No. Claude decides that. Where it starts none, the plugin only gives Claude more to read: its guide and the descriptions of its five agents. Where `session_routing` moved your conversation to another model, it also tells Claude which one that is. If you want an agent, ask for one in your prompt.

## How can I spend less in Claude Code?

It depends on your work. If nearly all of it is ordinary, type `/model sonnet`: that was the cheapest in our benchmark. If you do small and hard jobs in separate, short conversations, use Model Router: in our benchmark of single requests, with `session_routing` at `always`, a task cost <!--f saved-->25% less<!--/f--> on average than on Opus alone. If you keep Opus 5.6 at `xhigh` for hard work, leave `prompt_effort` on, as it is by default: with an earlier build of it, conversations cost <!--f settings_talk-->25% less<!--/f--> in [our benchmark](BENCHMARK_SETTINGS_2026-12.md). If your session is at `medium` and that is good enough for you, set it to `off`: with it a harder prompt runs at `high` or `xhigh` there, and costs more. If Claude starts agents in a Fable session, install the plugin: that work cost <!--f agents_fable-->50% less<!--/f--> per task there. The next answer has the ranges and the limits. Claude Code's own docs also advise `/clear` between unrelated tasks, and a lower effort for simple ones ([costs](https://code.claude.com/docs/en/costs)).

## Does it save money?

In our benchmark of <!--f month-->December 2026<!--/f--> it did, with the option [`session_routing`](GUIDE.md#session-routing) at <!--f setting-->`always`<!--/f-->. Each run was one request to `claude -p`, in a sandbox. Against Opus alone a request in an <!--f opus-->Opus 5.6<!--/f--> session cost <!--f saved-->25% less<!--/f--> on average (95% range <!--f saved_range-->18% to 31%<!--/f-->). All <!--f tasks-->48<!--/f--> requests together cost <!--f saved_all-->16% less<!--/f--> in dollars. It solved <!--f solved-->184 of 192<!--/f--> runs, and Opus alone <!--f solved_opus-->184<!--/f-->. At `xhigh`, conversations of six prompts [cost less with an earlier build of `prompt_effort`](BENCHMARK_SETTINGS_2026-12.md#conversations). With `session_routing` at `always` that isn't proven. Longer ones weren't measured. <!--f ran-->The measured build sorted prompts as this version does. `auto` sorts the same way where it acts.<!--/f--> That is the default, and it acts only in [the sessions it is for](GUIDE.md#session-routing). Those are at a terminal or in an app, where we haven't measured it. Where it doesn't act we claim no saving in an Opus session: our two rounds on work with agents, [one](BENCHMARK_0.3.1.md) and [the other](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md), found no proven difference in cost there.

In a Fable 5.2 session work with agents cost <!--f agents_fable-->50% less<!--/f--> per task on average, with no option changed (95% range <!--f agents_fable_range-->43% to 56%<!--/f-->). The agents then ran on Opus and Sonnet, and not on Fable. In an Opus 5.6 session it cost <!--f agents_opus-->13% less<!--/f--> (<!--f agents_opus_range-->2% to 23%<!--/f-->), but in dollars that isn't proven, so we claim no saving there. That was in <!--f agents_month-->December 2026<!--/f-->, at `medium` effort, on <!--f agents_of-->20<!--/f--> tasks that a command starting agents set off. By a rule fixed before the first paid run it is a win for Model Router. Each side solved <!--f agents_fable_solved-->21<!--/f--> of <!--f agents_every-->21<!--/f--> tasks, one run each, so these tasks can't show a loss of quality. One of them, a hard one, isn't in the cost.

The tasks don't show that you need Fable, since plain Opus 5.6 solved them too, for <!--f agents_plain_opus_bill-->$45.89<!--/f-->, against <!--f agents_fable_bill-->$49.21<!--/f--> on Fable with Model Router. Before the round we had read sessions on these tasks, and then changed the plugin's guide for Claude in one line. So the round doesn't tell what it saves on other work. And `xhigh` with Model Router is no saving against plain `medium`. In [the earlier round on Fable](BENCHMARK_FABLE_5.2.md), with an earlier version of the plugin, it cost <!--f fable_cross-->1.01 times<!--/f--> as much as without it at `medium` (95% range <!--f fable_cross_range-->0.85 to 1.21<!--/f-->). [The round's page](BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md) has every task and what to know before you quote it.

## Why not just use Sonnet?

If nearly all your work is ordinary, do that: type `/model sonnet`. `session_routing` at `auto`, its default, then leaves your conversations alone. In the same benchmark plain <!--f sonnet-->Sonnet 5.6<!--/f--> cost <!--f sonnet_saved-->44% less<!--/f--> per task, against Opus alone, and solved <!--f solved_sonnet-->181<!--/f--> runs of <!--f runs-->192<!--/f-->. Against plain Sonnet the work cost <!--f over_sonnet-->34% more<!--/f--> per task with Model Router, and <!--f over_sonnet_all-->43% more<!--/f--> in dollars. It solved <!--f router_to_sonnet_apart-->1.6 runs in 100 more<!--/f--> (95% range <!--f router_to_sonnet_apart_range-->1.9 in 100 fewer to 5.1 in 100 more<!--/f-->). **We haven't proven that Opus on the hard work is worth that.** Neither solved provably more. Of the <!--f stayed_runs-->86<!--/f--> runs that stayed on Opus <!--f stayed_solved-->80<!--/f--> were solved. Plain Sonnet solved <!--f stayed_sonnet-->76<!--/f--> in the same rounds. By the same rule plain Sonnet would have won against Opus too, at a lower price. [The benchmark's page](BENCHMARK_OPUS_5.6.md) has every task and what to know before you quote it.

## What does it cost?

The plugin is free, and Claude bills your plan or API account as usual. With `session_routing` or `prompt_effort` on, as both are by default, each prompt that is sorted costs about <!--f sort_usd-->a quarter of a cent<!--/f--> and <!--f sort_time-->most of a second<!--/f-->. In an Opus session with both on, a prompt can be asked about twice, for its model and for its effort, at the same time. A prompt that then gets more effort than your session has costs more too. On a plan such as Pro or Max you pay the same as before. There your usage limits count, and we haven't measured whether they last longer. A turn that ends with [unchecked code](GUIDE.md#the-check-before-a-turn-ends) costs a check and one more answer. To keep agents off costly models, set `max_tier`.

## Can I trust work a cheaper model did?

Trust the check, since an agent's report is only a claim. When an agent changed code and no check has run on it since, Claude is asked once to run the project's own. A document or an answer brings no such ask, so ask for a review where you want one. Code that your own conversation changes brings no such ask either, even while `session_routing` runs that conversation on a cheaper model. So ask Claude to run your tests there too. To keep agents off Haiku, set `min_tier` to `sonnet`.

## What happens when an agent gets it wrong?

Claude sends the call again, marked as a redo. The new run goes to your session's own model, in a Fable session to Opus first. If it was there already, it gets more effort, or a stronger model that your `max_tier` allows. It stays inside your limits ([redo](GUIDE.md#redo)).

## Does it change the main conversation's model?

Yes, at a terminal or in an app, where you never changed Claude Code's default and it is Opus 5.6 at `medium` effort ([not on every account](GUIDE.md#session-routing)). There `session_routing`, which is at `auto`, runs your conversation on a cheaper model where that suits the work, and a line in the chat says so. Where you saved a model or an effort above `medium`, or a project's settings name a model, it leaves your conversation alone unless you set the option to `always`. It also stands aside in `claude -p`. To turn it off everywhere, set it to `off`. A model that you pick stands for that session, until you type `/model-router on`. The desktop app doesn't tell the plugin what you chose before the first prompt, so name it in that prompt. With `always`, a new session sorts your prompts again. In a terminal, `Enter` in the `/model` list and `/model <name>` also save your pick for new sessions. `auto` leaves such sessions alone, until you choose **Default** in that list ([session routing](GUIDE.md#session-routing)). Press `s` in that list to switch for this session only.

## Which model versions does it use?

It asks for `haiku`, `sonnet`, `opus` or `fable`, and Claude Code picks the version, so a new one needs no plugin update. On a cloud provider that can be an older one, and you can [set the version yourself](GUIDE.md#third-party-providers). One exception: `session_routing` at `auto` acts only on Opus 5.6, in [the sessions it is for](GUIDE.md#session-routing). On a newer Opus it does nothing until an update of the plugin adds that one.

## Does anything leave my machine?

The plugin opens no network connection of its own. The guide and its notes go to your model provider with the conversation, like everything Claude reads. When an agent's context is full, the plugin can ask that provider for its summary [in Claude Code's place](SECURITY.md#what-it-sends). Where `session_routing` or `prompt_effort` acts, it also sends your prompts there, with the end of Claude's last answer, for Sonnet to sort. The records it keeps stay on your machine. They hold each agent call's short description, but no prompt and no brief ([what it stores](SECURITY.md#what-it-stores)).

## What if my organization blocks mods?

A mod is plugin code that runs inside Claude Code. Without it the plugin works through settings hooks, commands that Claude Code runs at set moments, and these need Node.js 18 or later. The guide, redos and the check still work, and your limits hold as an agent starts. If an agent still runs outside your limits, it is stopped at its next tool call. `session_routing`, `prompt_effort`, the pane, the status line and `/model-router` are gone. Without Node.js only your limits hold ([the full comparison](GUIDE.md#where-mods-are-blocked)). Where your organization blocks plugin hooks too, nothing of the plugin runs and no limit holds. Nobody tells you then, but `/plugin` shows it with `mod off`.

## What happens on an older Claude Code?

Versions 2.1.323 to 2.1.354 refuse to load the plugin from its GitHub marketplace, and name the version it needs. Versions before 2.1.271 can't load it either, and say that its manifest is invalid. Versions 2.1.271 to 2.1.322 load it without a check, but it isn't supported there. Run `claude update` first. The `stable` update channel is about a week behind, and `claude install latest` takes you off it. With Homebrew, use the `claude-code@latest` cask. With WinGet, run `winget upgrade Anthropic.ClaudeCode`. With apt, dnf or apk, upgrade from [the `latest` repository](https://code.claude.com/docs/en/setup#install-with-linux-package-managers).

## How do I turn it off?

For this conversation, run `/model-router off`. It is on again after `/clear` and in a new session. For good, set `routing_mode` to `off` in `/config`, or [where your app keeps the options](GUIDE.md#configuration). Your limits and the checks stop too. For one project, run `claude plugin disable model-router@claude-code-model-router --scope local` in its folder, in your shell. To leave only your own conversation alone, set `session_routing` and `prompt_effort` to `off`. To unload or remove the plugin, see [install, update and uninstall](GUIDE.md#install-update-and-uninstall).
