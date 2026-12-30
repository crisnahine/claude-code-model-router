# Six mixes of the two settings for agents: the rules, fixed before the first paid run

**Question:** a session on Opus 5.6 at `xhigh` hands work to agents. Which `agent_effort` and which `verify_gate` give the best work for the money?

**Runs:** Claude Code 2.1.358 with the plugin, `session_routing` and `prompt_effort` as shipped. Every task runs once in each of the six mixes of `agent_effort` (`high`, `medium`, `session`) and `verify_gate` (`true`, `false`), in an order drawn by a seed. In the coding tasks the request only says to have an agent do it, and nothing about a check, since the gate acts only there. The other tasks start their agents by a command that says how. Where anybody sees at once that the work isn't done (nothing was changed, a file that was asked for is missing, a shipped test fails), up to two follow-ups go into the same session and then one into a new one. Their cost counts too.

**Today** is `high` with `true`.

**`agent_effort`:** `medium` and `session` are each compared with `high`, over both states of the gate. A task counts once, with its two runs together.
- **Beats `high`** if the cost ratio (geometric mean over tasks) lies under 1 with its whole range, and it solves at most one run fewer. The range is of 97.5%, since there are two comparisons.
- **Also beats `high`**, at a higher cost, if it solves at least four runs more and none fewer on any kind of task.
- **Loses** if it solves three or more fewer, or if the ratio is 1 or more without four more solved.

**`verify_gate`:** `false` is compared with `true` on the coding tasks alone, over the three efforts.
- **`false` beats `true`** if the ratio lies under 1 with its whole 95% range and it solves at most one run fewer.
- **`true` stays** if `false` solves two or more fewer, or if the range reaches 1.

Anything else is undecided, and today's value stays.

**Also read, without a verdict:** whether one setting changes what the other does, how often the gate asked for a check, the time, and what the agents ran on.

**It is published whichever way it goes.**

**What it can't show:** sessions on other models or at other efforts, and losses of fewer than about one run in eight.
