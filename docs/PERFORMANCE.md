<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; <a href="README.md">Documentation</a> &nbsp;&middot;&nbsp; Previous: <a href="SECURITY.md">Security</a> &nbsp;&middot;&nbsp; Next: <a href="CLAUDE_CODE_DOCS.md">Built on the docs</a></p>
<!-- End of page head. -->

# Performance

What Model Router costs in time, disk and context. The times and sizes come from `python3 bench/overhead.py`, which needs Node.js 22.15 or later and Git, calls no model and works in throwaway folders. `--json` prints JSON.

Measured on 2026-12-29 with the code of 0.4.0: Apple M3 Pro (11 cores), macOS 27.2.1, Node.js 22.22.3, Claude Code 2.1.358. Each time is the median of 30 runs, and of 200 for the mod's handlers. The one-minute load was 3.0 as it began and 2.7 as it ended.

These times leave out Claude Code's own part, so they aren't what a person waits in a real session. Nobody has measured that on this version yet.

## Where the mod runs

The mod runs inside Claude Code, so a call waits for no process of its own. [SECURITY.md](SECURITY.md#what-it-runs) names the few that run beside it.

These are its handlers, timed in Node.js with a stand-in for Claude Code. So they leave out the time Claude Code takes to read settings and files for them, which is most of the wait.

| Handler | Median, ms |
| :- | -: |
| `tool.describe`, for the `Agent` tool, once until a compaction | 0.1 |
| `prompt.submit`, at a prompt of yours | 0.1 |
| `agent.spawn`, as an agent starts | 0.6 |
| `turn.step`, at a request of the main conversation | 0.1 |
| `turn.step`, at a request of an agent under `max_tier` | 0.2 |
| `tool.call`, at a Read of the main conversation | 0.003 |
| `tool.call`, at a shell command of an agent | 10 |

The last one runs a `git log`, which takes nearly all of its time. The mod's own part is about 0.1 ms.

Before the first of them, Claude Code loads the mod once, as a session starts. That took 180 ms, the median of ten starts of `claude -p` on Claude Code 2.1.358, measured by hand on 2026-12-28 at a load of 5. The bench doesn't time it.

Claude Code still starts the settings hooks beside the mod. Each sees that the mod runs and ends at once, after about 4 ms. Two of them can still start Node.js. `opened` does as a session starts, since the mod can't show yet that it runs. With `max_tier` set, `stopped` does where it was a hook of type `agent` that ended. An `Agent` call has five of them, a `Skill` call three, a `Workflow` call three and a `SendMessage` call two. Every other tool call has one, `step`.

### Before each tool call

`step` is there for a session in which mods are blocked and you set `max_tier` or `min_tier`. Claude Code can't start a hook for those sessions alone, so one `sh` starts before each tool call of everybody. It looks at four variables at most and ends, with no file read and nothing else started. With a limit and no mod it goes on to read the call. Medians of 100 calls, in ms, timed apart from the script on GitHub's machines on 2026-12-25, with a Windows that has Git's `bin` folder on its `PATH`:

| | Windows | macOS | Linux |
| :- | -: | -: | -: |
| An `sh` that does nothing | 27.9 | 7.9 | 0.6 |
| No limit set | 28.1 | 7.2 | 0.6 |
| A limit, and the mod runs | 28.1 | 7.5 | 0.6 |
| A limit, and mods are blocked, at a call of the main conversation | 43.2 | 11.7 | 2.9 |

With Git's `usr\bin` first on the `PATH`, Windows takes 18.9 ms for an `sh` that does nothing, and 34.4 ms in the last row.

An agent's own call takes longer there. A `head`, a `tr` and a `grep` look for `modelOverrides` in the settings files. Node.js starts too where the agent's model may be outside your limits: its name doesn't show that it is inside, or one of those files has such an entry. So it does where your `model-router.json` ranks a model, and where a `.git` file isn't as Git writes it. Medians of 100 calls of an agent inside the limit, in ms, from another run on GitHub's machines that day:

| | Windows | macOS | Linux |
| :- | -: | -: | -: |
| An `sh` that does nothing | 22.5 | 9.3 | 1.0 |
| No limit set | 21.7 | 9.3 | 0.7 |
| A limit, and mods are blocked | 103.9 | 19.8 | 7.2 |
| The same, with `modelOverrides` in the project's settings | 276.2 | 107.7 | 70.9 |

Four things take longer, and the script doesn't time them:

- The mod waits up to two seconds for Claude Code's settings. A source that misses that is read without waiting from then on, but under a limit an agent waits up to three more for a project's settings that are still unread.
- With [`session_routing`](GUIDE.md#session-routing) or [`prompt_effort`](GUIDE.md#effort-for-each-prompt) on, a prompt that Sonnet sorts waits for that, most of a second and never over 4. In an Opus session with both on, the two questions go out at the same time, so a prompt waits for the slower answer. Only the first prompt of a run such as `claude -p --effort xhigh` can wait for one after the other, up to 8 seconds. One that goes to Sonnet mostly doesn't wait for the second. In a Fable session that session routing keeps on Opus, `prompt_effort` can make that wait twice as long.
- With `verify_gate` on, the result of an agent's shell command waits until the mod knows which files changed. Claude Code runs five Git commands for that and the mod one more, or two on a branch with an odd sign in its name, such as `fix#12`. The mod looks at up to 200 changed files, code first. One more follows a command that moved the working copy to another commit, and up to two after one that names two Git calls which can do so. Those five also run as an agent starts, in the background, so its first command waits only for what is left of them. A command that names a Git call which can put code back or move to another commit, such as `git checkout` or `git commit`, waits for them once more before it runs. In a repository of 50,000 files they take about 0.2 s, and an agent's commands took no longer there than without that start (2.1.358). In a repository with another one inside that `.gitmodules` doesn't name, two more follow the five each time. The mod gives each Git command of its own four seconds, and asks for no list again where one took longer. A command Claude Code marks as read-only skips this, and so does a session where no agent has worked.
- The mod asks for the summary itself when an agent that a limit holds to another model runs out of room, and [on some models](#an-agents-effort-and-the-prompt-cache) for one whose effort the router changed. That request takes the place of Claude Code's own.

The pane reads the agents once a second while it is drawn and an agent works, and stops within a minute after that. While it is open in the desktop app, the mod also reads the session's model every two seconds, and draws nothing unless that changed.

What moves in [a look](GUIDE.md#the-looks) takes processor time in an app. This is what VS Code's drawing took of one core with 45 agents in the pane, over two minutes each (measured by hand on a Mac with 2.1.358, 2026-12-29):

| | `cast` | `night` | `board` | `tide` | `ladder` | Pane closed |
|---|---:|---:|---:|---:|---:|---:|
| 3 agents at work | 15.5% | 4.2% | 3.6% | 24.2% | 30.8% | 2.0% |
| All 45 at work, so the marks beside them stand still | 15.6% | 5.1% | 4.6% | 6.2% | 19.1% | 2.3% |
| None at work | 2.0% | 2.3% | 2.5% | 1.4% | 1.6% | 2.1% |

**Reduce motion** in `/config` stops what moves.

## Where mods are blocked

Each settings hook starts `sh` and Node.js, which take 26 ms with nothing to run. Cold is a session's first hook, and warm is a later one.

| Hook | Cold, ms | Warm, ms |
| :- | -: | -: |
| `opened`, at a session's start | 46 | 46 |
| `compacted`, after a compaction | 51 | 53 |
| `switched`, at a change of model | 45 | 46 |
| `prompt`, at each prompt | 56 | 56 |
| `command`, at a typed command or skill | 54 | 54 |
| `agent`, before an `Agent` call | 55 | 56 |
| `skill`, before a `Skill` call | 54 | 54 |
| `answered`, after an `Agent` call | 51 | 51 |
| `stages`, before a `Workflow` call | 49 | 49 |
| `message`, before a `SendMessage` call | 49 | 50 |
| `workflow`, after a `Workflow` call | 50 | 50 |
| `failed`, after an `Agent` call failed | 46 | 46 |
| `started`, as an agent starts | 50 | 49 |
| `stopped`, as an agent stops | 91 | 92 |
| `stop`, before a turn ends | 52 | 50 |

So an `Agent` call takes 248 ms in all when warm (`agent`, `started`, `stopped`, `answered`), and a turn takes 106 ms more (`prompt`, `stop`). [`step`](#before-each-tool-call) comes before each tool call on top of that. The `workflow` hook runs after a `Skill` call too.

Nine hooks can read transcripts, and then their times grow with those:

- `stopped` reads the agent's, up to 48 MiB. Where the agent's shell changed files, it also reads the last 4 MiB of the conversation's and of up to 20 other agents'. `step` reads the same, but only of an agent outside your limits.
- `agent` reads the last 1 MiB of the conversation's to see whether you typed `ultrathink`, and up to 48 MiB where the turn is longer. It does so only where your session's effort is above `agent_effort`. It waits up to 0.4 seconds for the row of its own call, with that word or without it, since only that row shows that nothing is still to come. That took up to 70 ms for each call (measured by hand on 2.1.355 and 2.1.358). With no `max_tier`, `agent` also goes back up to 48 MiB where the turn runs on another model than the session's, to see what brought it.
- `prompt` reads the last 1 MiB of the conversation's, and goes further back only where that doesn't show which guide Claude read, up to 48 MiB.
- `stop`, and the `prompt` that brings a report, read the last 4 MiB of the conversation's while an agent's work is unchecked.
- `answered`, and that `prompt` too, read as much until Claude was told that no check has passed. A call that another hook refused shows only there.
- `started` reads as much after a skill that starts an agent, to tell that agent from one that Claude called.
- `message` reads those of the agents that share the name it goes to, where more than one does. With a limit set it also reads that of an agent the session's file doesn't list, and the conversation's before it refuses.
- `stop` goes back up to 48 MiB where the turn ended on another model than the session's, to see what brought it. It does so in `claude -p` too, while an agent's work is unchecked, to tell the run's own limits from words of a prompt.

For an agent that ended with no `SubagentStop`, the hook that learns of it reads what `stopped` would: `answered`, `failed`, `prompt` or `stop`. It waits up to 0.4 seconds for the last rows.

The script times `stopped` and `prompt` on a transcript of 1 MB, and none of the rest.

On Windows a hook that reads the project also starts Git once for each working copy in which your session, or the agent, is in a folder below its root. Nobody has timed that.

Node.js gets 6 seconds to answer. After that `guard.sh` answers in its place for `prompt`, `command`, `agent` and `skill`. For `step` it does so from an agent's second failure in a row, and for `stages` and `message` nobody does, since the agent's next tool call asks again. Without Node.js, or with one older than 18, `guard.sh` answers alone, for `step` too. The whole hook then takes 34 to 80 ms, `hook.sh` included, and about 30 ms more for a call whose name a variable such as `ANTHROPIC_DEFAULT_SONNET_MODEL` gives a model. `hook.sh` ends a guard that hasn't answered after 7 seconds, or after 2 or 3 where Node.js was there and failed.

## On disk

Sizes after 1,000 calls. After 3,000 none had grown by more than 1%.

| What | Bytes | Kept |
| :- | -: | :- |
| The session's record, one copy (mod) | 7,007 | with the transcript |
| One day's counts, in the plugin's store (mod) | 14,874 | 180 days, 100 names a day |
| `sessions/<id>.json` (settings hooks) | 23,333 | 14 days, 100 calls and 100 agents |

Claude Code adds a copy of the record to the transcript once in each turn that changed it, and a transcript only grows. A hundred turns that each start one agent add 479,756 bytes. A session that starts no agent adds little: the record with the guide Claude read, and a copy where a prompt names a model, where the guide changed, or where `/model-router` switches the routing. With `session_routing` on, a copy also comes with the first prompt, at a compaction and where the conversation changes its model.

[SECURITY.md](SECURITY.md) says what each one holds.

## In context

What Claude reads from the plugin, in characters. Sizes are for an Opus session with no option set. The script prints each of them.

Every session reads the first two, whether it starts an agent or not. They stand in its first message, behind the tools and the system prompt. Those are the same as without the plugin, byte for byte, so a session finds them in the prompt cache as any other does (case `shared-start` of `tools/facts.py`). It writes the two to the cache once, about 920 tokens: $0.007 on Opus 5.6. Each agent that can start agents reads them too, from its second request on.

Where your organization [manages Claude Code](SECURITY.md#which-part-runs), the guide goes into the descriptions of the `Agent` and `Workflow` tools instead. With a subscription's one-hour cache, the first such session on a model in an hour then writes the text of all tools and the system prompt: 14,244 tokens in `claude -p`, $0.11 on Opus 5.6.

A guide that `/model`, an install or an update changed stands under the list of agents from the next `/compact` on.

| Text | When | Characters |
| :- | :- | -: |
| The plugin's five agents: names, descriptions and tools | with the list of agents | 948 |
| The [guide](GLOSSARY.md#the-plugin) for choosing a model | under the list of agents. Without the mod, as a note at the first prompt and after a compaction | 1,713, or 1,378 to 1,745 under `max_tier` |
| The line on scripts | in the `Workflow` tool's description (mod, only where your organization manages Claude Code) | 103 |
| Start note, read by the agent | as an agent starts | 527 for `general-purpose` and `claude` (141 with `verify_gate` off), 141 for `Plan`, 81 for any other but the plugin's own five and forks. A brief that has the sentence on clear instructions already saves those 81 |
| What a brief needs | once in a conversation, and again after a compaction, beside the answer to its first agent or workflow | 262 |
| Ask for a check | once for each batch of code an agent changed and nothing checked, before the turn ends | 522, or 707 where nobody watches, as in `claude -p` (not in the script) |
| No check has passed | once for each batch, beside the agent's report | 161 |
| Files an agent's shell changed | beside the report | about 220 and the names, eight at most |
| The guide once it changed | at the next prompt after `/model`, a new limit, or `/model-router on` or `off` | 1,777, or 1,809 under `max_tier: opus`, or 162 where none holds any more |
| The model your conversation runs on (mod only) | with `session_routing` on, once that isn't your session's, and at each change | about 100 (not in the script) |
| `/model-router:route` | when you type it | 7,256, and 2,879 of policy |

The mod also leaves out text that Claude Code would give [most agents](GUIDE.md#the-skills-an-agent-hears-of): the list of Claude Code's own skills, about 6,500 characters as an agent starts and again after its compaction. The row of a skill whose topic the agent is told of stays, about 1,200 characters for `claude-api` and 1,450 for `dataviz`. The definition of the tool `ReportFindings` goes too, 2,620 characters as JSON in each request (by hand on 2.1.358), most of them read from the prompt cache. The cases `skill-list` and `findings-tool` of `tools/facts.py` show that both are gone.

The guide isn't there [where Claude has nothing to choose](ARCHITECTURE.md#what-claude-is-told), as in a session on Haiku. With `routing_mode` at `off`, Claude reads only the list of agents, and `/model-router:route` when you type it.

### An agent's effort and the prompt cache

An agent that the router holds to an effort sends each request at that one, and so does a fork that it starts. When its conversation is full, Claude Code asks for the summary at your session's effort. What that costs depends on the model:

- **From Fable 5.1, Opus 5.5, Sonnet 5.5 and Haiku 5.5 on: nothing.** Claude Code states the other effort after the conversation, as it does after `/effort`, and [keeps the cache](https://code.claude.com/docs/en/prompt-caching#changing-effort-level). Its own summary is as good or better, so the mod leaves it alone.
- **On an older model, or with `CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS` set: the whole conversation.** The request would find none of it in the cache. With a full window of a million tokens that is over $5 on Opus 4.8. So the mod asks for the summary itself, at the agent's effort. Where that fails, Claude Code makes its own.

A summary by the mod passes over `PreCompact` hooks. So where your settings have one, Claude Code makes the summary, but not for an agent that a limit holds to another model. The mod can't see such a hook of a plugin's. With a HIPAA configuration a new effort costs the cache too, but there Claude Code's [built-in guard](SECURITY.md#which-part-runs) keeps an agent's compaction from the mod. So Claude Code makes that summary, at your session's effort, and it finds none of the agent's conversation in the cache.

The requests that say how an agent in the background gets on go out at `low` effort in a terminal, and at the session's with the Agent SDK's `agentProgressSummaries`. No hook hears of them.
