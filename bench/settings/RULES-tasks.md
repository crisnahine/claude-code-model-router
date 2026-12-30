# Two settings for ordinary prompts: the rules, fixed before the first paid run

**Question:** somebody keeps a session on Opus 5.6 at `xhigh`. Which mix of `session_routing` and `prompt_effort` gives them the best work for the money?

**Runs:** Claude Code 2.1.358 with the plugin, one request in each session, 48 tasks graded beforehand by how often today's models solved them (8 hard, 16 medium, 24 easy) once in each of four arms, 192 runs, in an order drawn by a seed. One arm is Claude Code at `medium` without the plugin. Every session has its model and its effort from its own settings file, as somebody has them who saved a default. Where anybody sees at once that the work isn't done (nothing was changed, a file that was asked for is missing, a shipped test fails), up to two follow-ups go into the same session and then one into a new one. Their cost counts too.

| Mix | `session_routing` | `prompt_effort` |
| :- | :- | :- |
| today | `auto`, which does nothing at `xhigh` | `off` |
| effort | `auto` | `on` |
| routing | `always` | `off` |
| plain-medium | no plugin | no plugin |

`always` with `on` does the same as `always` alone where a session has one prompt, so the round of whole conversations measures that mix.

**A mix beats today if both hold:**
1. A task costs less with it: the mean ratio over the tasks (geometric) lies under 1 with its whole range. The range is of 97.5%, since two mixes are compared with today.
2. It solves at most one run fewer than today.

**It loses** if it solves three or more runs fewer, or the ratio itself is 1 or more. Anything else is undecided, and today's setting stays.

**The best** is the cheapest of those that beat today. Where the range of the ratio between two of them reaches 1, it is the one that keeps the person's own model.

**Also read, without a verdict:** every mix against plain Claude Code at `medium`, which anybody can set by hand. If that is as good for less, the page says so. Also each mix by easy, medium and hard tasks and by where the sorter sent them, the time of a run, and where each ran.

**It is published whichever way it goes.**

**What it can't show:** conversations of many prompts, sessions at a terminal, other models or efforts. With 48 runs a mix, a loss of quality of one run in 16 can stay hidden.
