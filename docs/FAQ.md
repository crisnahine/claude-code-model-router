<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="GUIDE.md">Guide</a> &nbsp;&middot;&nbsp; Next: <a href="ARCHITECTURE.md">Architecture</a></p>
<!-- End of page head. -->

# Model Router FAQ: questions about the Claude Code model router

Short answers about the Claude Code plugin with the id `model-router`. The [guide](GUIDE.md) has the details.

## What is Model Router?

Model Router is a Claude Code plugin that sets the model and effort of each agent Claude starts. It keeps what Claude names inside your limits and fills in what a call leaves out. It runs a second try one step higher, and goes around a model whose calls fail. It also pushes long work to agents, and asks for a check on what they changed. It is free and open source under Apache-2.0, an independent project by Cris Nahine that Anthropic neither made nor endorses. It needs Claude Code 2.1.354 or later ([install it](GUIDE.md#install-update-and-uninstall)).

## Does it pick the model, or does Claude?

Claude does, from a table the plugin gives it. Haiku finds and reads, Sonnet writes and fixes to a clear brief, and Opus takes judgment calls such as a design or a review. The router keeps that choice inside your limits. When a call names no model, the router uses your rule for that agent, then the agent's own `model`, then `CLAUDE_CODE_SUBAGENT_MODEL`. With none of these, an agent that only reads gets Haiku and any other gets Sonnet. The router never reads the brief ([guide](GUIDE.md#who-decides-the-model)).

## Why did an agent run on Sonnet when I wanted Opus?

Three things can do that. A model named on a call runs no stronger than your session's own, so a Sonnet session gives Sonnet. From an Opus session, a call that names no model starts on Sonnet, to keep everyday work off the costly model ([guide](GUIDE.md#a-first-run-goes-under-the-sessions-model)). And `max_tier` caps every agent. To get Opus, write a sentence that starts with "use", such as "Use opus for the review.", or add a rule for the agent to `~/.claude/model-router.json`. "Using opus" and "no, use opus" don't count. `/model-router explain` says what a call would run on, and why.

## Does it make Claude use subagents?

Yes, once Claude has done a lot of work itself in one turn. After about 100,000 characters of its own reads, searches, edits and commands, or 200,000 once it has edited a file or run code, Claude gets a note to hand the work over. Under the default `delegation` of `strict`, its next tool calls are refused until it starts an agent. Set `delegation` to `on` in `/config` to keep the note without refusals, or to `off` for neither. In a short session that never reaches the limit, the plugin only routes the agents Claude starts on its own ([guide](GUIDE.md#delegation)).

## What happens when a subagent gets it wrong?

Claude sends the call again with "Redo:" in front of its description, and the new run goes one step higher. That is more effort first, then the next stronger model. Work that began on Sonnet at `medium` goes to Sonnet at `high`, then to Opus at `medium`. A redo stays inside your limits, and with no `max_tier` it goes no higher than your session's model or one you asked for. A workflow stage is never redone ([guide](GUIDE.md#redo)).

## Can I trust work a cheaper model did?

Trust the check, since an agent's report is only a claim. When an agent changed files and nothing has checked them, Claude is asked once before the turn ends to run the tests, type check or linter. For work no command can check, such as a document, it is asked for a review by `model-router:reviewer`, which runs on Opus. A failed check brings a redo one step higher. The files an agent's shell commands change are found through Git, so outside a Git working copy they go unnoticed and no check is asked for ([guide](GUIDE.md#the-check-before-a-turn-ends)). To keep agents off Haiku, set `min_tier` to `sonnet`. [TESTING.md](TESTING.md) has the measured results.

The [benchmark](BENCHMARKS.md) asks this from an Opus session, on 24 tasks run 4 times each. Model Router solved 93 of 96 runs at 0.88 times the cost and 1.24 times the wall time of Claude Code's defaults, whose subagents inherit Opus and solved 92, and the rule shows no difference. A wakeup is Claude Code's `ScheduleWakeup` tool, which resumes the session later. Without the time some runs sat waiting on a wakeup they had set, it took 0.97 times the wall time. Neither the 1.24 nor the 0.97 total is beyond noise. Comparing each task's median run, it was slower on 13 of the 24 tasks (14 without the waits), and the median task ratio was 1.09 (1.22 without), also within noise. It had 12 runs sit on a wakeup against 4 for the defaults. Its runs cancelled none of the wakeups they set, while `plugin-held` runs cancelled 5 of 11, so in headless use (`claude -p`) that wait may be part of its wall time. That pattern was found after the fact, so it is only a hint. On the 5 security-review tasks, where its reviewer runs on Opus, it cost 1.22 times the defaults, beyond noise. A patched build that holds every first run under Opus, run only in the benchmark, cost 0.58 times as much and solved 91, but the rule gives it no WIN: its pass rate could be 15 points behind. These tasks mostly don't tell models apart: with every subagent on Haiku, 90 were solved.

## Does it cost anything?

The plugin is free and makes no model call of its own, with one exception: under a limit, it makes the summary of an agent that ran out of room, in place of Claude Code's. The agents Claude starts bill to your plan or API account as usual. The check before a turn ends costs one more turn when it asks. [PERFORMANCE.md](PERFORMANCE.md) has the time the plugin takes, and [BENCHMARKS.md](BENCHMARKS.md) holds the cost and quality results.

## What does it add to the context?

A session starts with the short descriptions of its five agents and nothing else. Claude gets the table of models with its first agent's result, and the delegation note if it reaches the limit on its own work. With `delegation` at `off`, the table comes with your first prompt. Agents start with a sentence or a short note, and Claude reads a line now and then, such as when work comes back unchecked. The status line, the pane and the answers of `/model-router` never reach Claude. [PERFORMANCE.md](PERFORMANCE.md) has the size of each text.

## Does anything leave my machine?

The plugin opens no network connection of its own. What it adds to Claude's context goes to your model provider with the conversation, as the briefs Claude writes do. What it keeps stays on your machine: counts, models, token and cost figures, and the names of changed files. To find the run a redo repeats, it also keeps each agent call's short description. It stores no prompt and no brief ([SECURITY.md](SECURITY.md)).

## Which models does it use?

It asks for `haiku`, `sonnet`, `opus` or `fable`, and Claude Code picks the version, so a new model needs no plugin update. On a cloud provider the version can be older: `haiku` runs Haiku 4.5 on Amazon Bedrock, Claude Platform on AWS, Google Cloud and Microsoft Foundry. To choose it yourself, set `ANTHROPIC_DEFAULT_HAIKU_MODEL` or `ANTHROPIC_DEFAULT_SONNET_MODEL` under `env` in `~/.claude/settings.json` ([guide](GUIDE.md#third-party-providers)). `max_tier` sets the strongest model an agent may run on and `min_tier` the weakest. `/model-router models` shows which are in use here, outside your limits, blocked by your organization, or resting after failed calls.

## What if my organization blocks mods?

The plugin then works from settings hooks, which need Node.js 18 or later on your `PATH`. They still set each agent's model and effort, hold your limits as an agent starts, run redos and ask for the check. You lose `/model-router`, the status line, the pane, the session check, the push to use agents, and the routing of workflow stages. Without Node.js nothing is routed, and your first prompt brings a message that says so. A `max_tier` or `min_tier` you set still holds: an agent starts only when its call names a model inside it ([guide](GUIDE.md#where-mods-are-blocked)).

## What happens on an older Claude Code?

Update it first, with `claude update`. Versions 2.1.323 to 2.1.353 refuse to load the plugin from its GitHub marketplace. Older ones don't check the version, and the plugin isn't supported there.

## What about a skill that forks, or a settings file it can't read?

A skill with `context: fork` starts an agent of its own, and so does a fork you start yourself. Where the mod runs, each request of such an agent is held to `max_tier` and `min_tier`. Where mods are blocked, the skill or fork is refused if its model is outside your limits or can't be told, and the message says what to change. If a project's settings file can't be read, it could hide a setting that moves agents to another model. No agent starts there until you fix the file that the message names.

## Can a repository turn Model Router off?

Yes. A project's `.claude/settings.json` or `.claude/settings.local.json` can set `disableAllHooks` to `true`, or this plugin's `enabledPlugins` entry to `false`. Nothing in the plugin can see that, so look for those keys in a repository you don't know. To turn it back on for one session, start `claude --settings '{"disableAllHooks": false}'`, or `claude --settings '{"enabledPlugins": {"model-router@claude-code-model-router": true}}'` where the entry is `false`.

## How do I turn it off?

For this session, run `/model-router off`. For every session, set `routing_mode` to `off` in `/config`. Both also stop your limits, the refusals and the checks. To drop one part, set `delegation` to `on` or `off`, or `verify_gate` to `false`. To leave one agent alone, give it `"route": false` in `~/.claude/model-router.json`. To unload the plugin, run `claude plugin disable model-router@claude-code-model-router` in your shell ([guide](GUIDE.md#configuration)).

## How do I see what it did?

A line under each agent call names the model, why, and the effort. The pane shows every agent of the session on a ladder of the models, with its time and cost, and `/model-router view` opens or closes it. `/model-router usage` adds up calls, changes, tokens and Claude Code's own cost estimate for each agent, over 7 days or the number you give. For a script, `usage`, `models` and `explain` take `--json`. `claude -p` puts `model-router: ` before the answer, so cut that first ([guide](GUIDE.md#in-a-script)).

## Does it change the main conversation's model?

Only when you pick one. A new session that starts below Opus or Fable at `medium` effort, or Sonnet at `high`, brings one question before your first prompt. Your pick runs Claude Code's `/model` and `/effort`, which also become your default for new sessions. `/model-router check off` stops the question ([guide](GUIDE.md#the-session-check)).
