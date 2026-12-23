---
name: route
description: Says which model and effort fit a task, how to brief and split it, and when to redo. Use when the user asks which model should do something, why an agent ran on a model, or whether it's routed right.
argument-hint: "[task description]"
disable-model-invocation: true
---

# How this task would be routed

## Task

$ARGUMENTS

## Current policy

Model Router adds its policy beside this prompt, under the line "Model Router's policy here": the limits, the model and effort of each level, and what a call that names no model runs on for each agent. Take the models and efforts from it, since the user's own settings can move them. With no such text beside this prompt, Model Router hasn't said what it does in this session: say so, and go by the table below.

## What the router does

Model Router keeps the `model` and `effort` an Agent call names, within the user's cap (with no `max_tier` set, up to this session's model, unless the user's prompt asks for a stronger one) and, with `min_tier` set, floor, and fills in the effort when a call names only a model. A call that names no model runs on its agent's own model (the parent's, for `model: inherit`), else on `CLAUDE_CODE_SUBAGENT_MODEL` when it is set, else at the level its tools put it: `lookup` for an agent that can't edit, write or run commands and for the built-in Explore, Plan, web-fetch and claude-code-guide, `standard` for any other. A rule in `model-router.json` can set the model or raise the level. A call that names no model goes no higher than the strongest model under the session's when that model is above `haiku`: `sonnet` from an Opus session, `opus` from a Fable session, unless the user's own rule, agent file, settings or a sentence like "use opus for this" ask for more. The router never reads the brief. So name both on each call, from the table below. The Agent tool sets `effort` only when instructions ask for it, and this skill asks for it.

`/model-router explain` shows the user what one call would run on and why, with `--agent <name>`, `--model <model>` or `--effort <effort>` for what the call names. It is the user's command and not a tool, so name it, with those flags filled in, when the user wants the exact answer for a call.

## Which model and effort fit the work

Judge the work by whether it has a check to run (tests, a recompute, a reread against the brief) and how open-ended it is. A contract and a code change can sit on the same row.

| Work | `model` | `effort` | For example |
| :- | :- | :- | :- |
| Finding, reading and listing, where a wrong answer is easy to spot | `haiku` | `medium` | the files that import a module, the open invoices in a sheet, the dates in a letter |
| Writing and fixing code, figures and documents to a brief that settles the approach | `sonnet` | `medium` | a function to its spec, a bug fixed against a failing test, a refactor inside one module, a contract summarized, an email drafted from an outline |
| A judgment call with an open approach or no check to run: a design, a review, a rewrite | `opus` | `high` | two designs compared, a diff reviewed for security, a bug's cause with no reproduction, a slow report rewritten for speed |

`fable` has no row: it is for the session itself. A subagent runs on it when a redo climbs there, a rule sets its level, or the call names it.

The policy above lists the role agents' own models. A call that names no `model` runs on its agent's own model, so name one when the work needs a different level. Under `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` a `model` on a call has no effect, so name only `effort`.

## How to split the work

- Hand off work that reads a lot for a short answer, parts that don't need each other, and finished work that needs a fresh look. A small change, or steps that each build on the last, is quicker in the session itself, which keeps the plan, the briefs and the answer. A job in parts gets one agent per part.
- Split into independent pieces and start them in one message so they run in parallel, when they don't touch the same files.
- Where no check can show a wrong result, start on `opus` at `high`: a wrong result from a cheaper run can pass unseen.
- On long work, have each agent write its result to a file and reply with the path and a short summary, so the result survives a long conversation. The next agent or the reviewer reads it from that path.
- Use the agent that fits the work, from any plugin or the project. When none fits, the role agents in the policy above cover search, build, verify, plan and review.
- For AI models, clear instructions are the exact key to unlocking their potential, and the agent starts without your context, so its brief carries the objective and what done looks like, the output to report and its shape, the files, documents, pages or commands to use, the boundaries (what is out of scope, what not to change, any rule to keep), and how to verify the result, with the check it ran and its output in the report.
- Have code changes verified, and reviewed when they are risky or cross-module. `model-router:reviewer` can't run git, so it reads the change from a diff file the brief names, such as one `git diff > review.diff` wrote. Other work gets a check that fits it, such as figures recomputed or a document read against the request.

## Redo or continue

- Mark a redo only when a check failed or the report shows a gap, such as a part left out or no output from the check it was asked to run. Put "Redo:" in front of the same `description`, on the same agent, so the redo is found however its brief is rewritten. Workflow stages are never redone.
- A redo runs above the run it redoes. If you name a `model` or `effort` that asks for more than that run, it runs as named; if you name the same or less, or nothing, it climbs from the run it redoes, the one of the same agent and `description` that finished in this session in the last 30 minutes, or what the call would run at unmarked when there is none: one `effort` step up while that run was below `high`, else the next stronger `model` at one `effort` level below that run's and at least `medium`, else one more `effort` step. When `CLAUDE_CODE_EFFORT_LEVEL` or `CLAUDE_CODE_SUBAGENT_EFFORT` sets the effort, it goes straight to the next stronger `model`. To pick the lever yourself, name it: `effort` one step up for work that was skipped (a file not read, a check not run), a stronger `model` for work that tried and was wrong.
- Continue a run cut short by its turn limit or an API error with `SendMessage` to its agent ID, which keeps its history. Don't send it again.

## Output

When the user asked which model to use or why one was used, answer with the row of the table the work fits, the model and effort it gives, and any limit or rule in the policy that moves the call off them. Otherwise go straight to delegating.
