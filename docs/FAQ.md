<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="GUIDE.md">Guide</a> &nbsp;&middot;&nbsp; Next: <a href="ARCHITECTURE.md">Architecture</a></p>
<!-- End of page head. -->

# Questions about Model Router

Short answers. The [guide](GUIDE.md) has the details.

## What is Model Router?

A free, open-source plugin for Claude Code. It helps Claude choose a model for each agent it starts, holds that choice to your limits, and shows you what ran and why. It needs Claude Code 2.1.355 or later ([install it](GUIDE.md#install-update-and-uninstall)). It is an independent project by Cris Nahine, not made or endorsed by Anthropic.

## Does it pick the model, or does Claude?

Claude does, since Claude knows the work. The plugin gives it a short guide: Haiku to find single things and run checks, Sonnet to make complete lists, apply written rules and write to a clear brief (the task as Claude words it for the agent). The rest gets no model, so it runs on your session's own. In a Fable session Claude names Opus for it. The plugin never reads the brief to decide. It moves one agent by itself: the built-in Explore goes to Haiku when its call names no model ([who decides](GUIDE.md#who-decides-the-model)).

## Why did an agent run on Sonnet when I wanted Opus?

Claude took the work for something that written rules, given files or a clear brief settle, the agent's own file or a rule names Sonnet, or `max_tier` caps every agent. The line under the call says which. To get Opus, say so in your prompt, such as "Use opus for the review.", or [write a rule for the agent](GUIDE.md#rules-files).

## Does it make Claude start more agents?

No. Claude decides that. Where it starts none, the plugin only adds its guide, a line on workflow scripts and the descriptions of its five agents to what Claude reads. If you want Claude told once, on long work, what agents are good for, set [`delegation`](GUIDE.md#delegation) to `on`.

## Does it save money?

As the plugin comes, that isn't proven. One option has been measured on its own. With session_routing at auto, Model Router won this benchmark: it cost less, and what it solved stayed within the limit. On these 40 tasks, each typed plainly into an Opus 5.6 session at medium, 6 times a side, a task cost 22% less on average with Model Router and session_routing at auto until it was solved. The 95% range is 14% to 29% less. All tasks together cost 0.86 times as much. A plain Sonnet 5.6 session did the same tasks for 0.53 times the cost of the Opus session (95% range 0.51 to 0.55) and solved 234 of 240 runs. Against that Sonnet session the work cost 1.48 times as much with Model Router (95% range 1.35 to 1.63). That was with [an option](GUIDE.md#session-routing) that is off by default. Each session had one request and at most three follow-ups. In a long conversation the first hard request moves it to Opus, where it stays, so less is saved there, or nothing. This round didn't measure that. Without that option we claim no saving: the round of 0.3.1 found no proven difference in cost. [The benchmark of 0.3.2](BENCHMARK_0.3.2.md) has every task, the rule and what the round doesn't show.

The plugin is free, and the agents Claude starts bill to your plan or API account as usual. A turn that ends with [unchecked code](GUIDE.md#the-check-before-a-turn-ends) costs a check and one more answer. To keep agents off costly models, set `max_tier`.

## Can I trust work a cheaper model did?

Trust the check, since an agent's report is only a claim. When an agent changed code and no check has run on it since, Claude is asked once to run the project's own. A document or an answer brings no such ask, so ask for a review where you want one. To keep agents off Haiku, set `min_tier` to `sonnet`.

## What happens when an agent gets it wrong?

Claude sends the call again, marked as a redo. The new run goes to your session's own model, in a Fable session to Opus first. If it was there already, it gets more effort, or a stronger model that your `max_tier` allows. It stays inside your limits ([redo](GUIDE.md#redo)).

## Does it change the main conversation's model?

Only when you ask for it. After `/model-router check on`, a new session on a model or effort too low for planning brings one question, and your pick there switches the model and the effort ([session check](GUIDE.md#the-session-check)). With `session_routing` at `auto`, a prototype that is off by default, your conversation runs on a cheaper model where that suits the work ([session routing](GUIDE.md#session-routing)).

## Which model versions does it use?

It asks for `haiku`, `sonnet`, `opus` or `fable`, and Claude Code picks the version, so a new one needs no plugin update. On a cloud provider that can be an older one, and you can [set the version yourself](GUIDE.md#third-party-providers).

## Does anything leave my machine?

The plugin opens no network connection of its own. The guide and its notes go to your model provider with the conversation, like everything Claude reads. When an agent's context is full, the plugin can ask that provider for its summary [in Claude Code's place](SECURITY.md#what-it-sends). With `session_routing` at `auto`, which is off by default, it also sends your prompts there, with the end of Claude's last answer, for Sonnet to sort. The records it keeps stay on your machine. They hold each agent call's short description, but no prompt and no brief ([what it stores](SECURITY.md#what-it-stores)).

## What if my organization blocks mods?

A mod is plugin code that runs inside Claude Code. Without it the plugin works through settings hooks, commands that Claude Code runs at set moments, and these need Node.js 18 or later. The guide, redos and the check still work, and your limits hold as an agent starts. One that runs outside them all the same is stopped at its next tool call. The pane, the status line and `/model-router` are gone. Without Node.js only your limits hold ([the full comparison](GUIDE.md#where-mods-are-blocked)). Where your organization blocks plugin hooks too, nothing of the plugin runs and no limit holds. Nobody tells you then, but `/plugin` shows it with `mod off`.

## What happens on an older Claude Code?

Versions 2.1.323 to 2.1.354 refuse to load the plugin from its GitHub marketplace, and name the version it needs. Versions before 2.1.271 can't load it either, and say that its manifest is invalid. The ones between load it without a check, and it isn't supported there. Run `claude update` first. The `stable` update channel is about a week behind, and `claude install latest` leaves it. With Homebrew, use the `claude-code@latest` cask. With WinGet, run `winget upgrade Anthropic.ClaudeCode`. With apt, dnf or apk, upgrade from [the `latest` repository](https://code.claude.com/docs/en/setup#install-with-linux-package-managers).

## How do I turn it off?

For this session, run `/model-router off`. For every session, set `routing_mode` to `off` in `/config`, or [where your app keeps the options](GUIDE.md#configuration). Your limits and the checks stop too. To unload or remove the plugin, see [install, update and uninstall](GUIDE.md#install-update-and-uninstall).
