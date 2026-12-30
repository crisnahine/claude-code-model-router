# Whole conversations in four mixes of two settings: the rules, fixed before the first paid run

**Question:** somebody works through a conversation of several prompts on Opus 5.6 at `xhigh`. Which mix of `session_routing` and `prompt_effort` gives them the best work for the money?

**Runs:** Claude Code 2.1.358. One run is one conversation: its prompts are typed one after the other into one session, each once the answer to the last is there. conf.py has the conversations. Each has ordinary and hard prompts in an order fixed beforehand. Every conversation runs once in each arm, in an order drawn by a seed.

| Arm | `session_routing` | `prompt_effort` |
| :- | :- | :- |
| today | `auto`, which does nothing at `xhigh` | `off` |
| effort | `auto` | `on` |
| routing | `always` | `off` |
| both | `always` | `on` |

Every session has its model and its effort from its own settings file, as somebody has them who saved a default. The cost of a conversation is what Claude Code counts for it, with the plugin's own sorting questions.

**A mix beats today if both hold:**
1. A conversation costs less with it: the mean ratio over the conversations (geometric) lies under 1 with its whole range. The range is of 98.3%, since three mixes are compared with today.
2. Over all prompts it solves at most two fewer in 100 than today.

**It loses** if it solves six or more in 100 fewer, or the ratio itself is 1 or more. Anything else is undecided, and today's setting stays.

**The best** is the cheapest of those that beat today. Where the range of the ratio between two of them reaches 1, it is the one that keeps the person's own model.

**Also read, without a verdict:** what each setting does beside the other, the cost by the place of a prompt in its conversation, where each prompt ran, and the time.

**It is published whichever way it goes.**

**What it can't show:** Claude Code without the plugin, pauses between prompts, a person's corrections, `/clear`, other models or efforts.
