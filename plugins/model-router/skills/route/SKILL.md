---
name: route
description: Says which model and effort fit a task, how to brief and split it, and when to redo. Use when the user asks which model should do something, why an agent ran on a model, or whether it's routed right.
argument-hint: "[task description]"
disable-model-invocation: true
allowed-tools:
  - Bash(sh "${CLAUDE_PLUGIN_ROOT}/scripts/model-router.sh" --data-dir "${CLAUDE_PLUGIN_DATA}" policy *)
  - Bash(sh "${CLAUDE_PLUGIN_ROOT}/scripts/model-router.sh" --data-dir "${CLAUDE_PLUGIN_DATA}" explain *)
---

# How this task would be routed

## Task

$ARGUMENTS

## Current policy

!`sh "${CLAUDE_PLUGIN_ROOT}/scripts/model-router.sh" --data-dir "${CLAUDE_PLUGIN_DATA}" policy --routing-mode='${user_config.routing_mode}' --max-tier='${user_config.max_tier}' --min-tier='${user_config.min_tier}' --verify-gate='${user_config.verify_gate}' --session-check='${user_config.session_check}' --delegation='${user_config.delegation}' --session-family='${user_config.session_family}' --session-id='${CLAUDE_SESSION_ID}'`

## What the router does

Model Router keeps the `model` and `effort` an Agent call names, within the user's cap (with no `max_tier` set, up to this session's model, and from an Opus or Fable session one model lower unless the call is a review or a design or a redo; a "use" sentence in the user's prompt raises both) and, with `min_tier` set, floor, and fills in the effort when a call names only a model. A call that names no model runs on its agent's own model (the parent's, for `model: inherit`), else on `CLAUDE_CODE_SUBAGENT_MODEL` when it is set, else at the level its tools put it: `lookup` for an agent that can't edit, write or run commands and for the built-in Explore and Plan, `standard` for any other. A rule in `model-router.json` can set the model or raise the level. A call that names no model goes no higher than the strongest model under the session's when that model is above `haiku`: `sonnet` from an Opus session, `opus` from a Fable session, unless the user's own rule, agent file, settings or a sentence like "use opus for this" ask for more. The router never reads the brief. So name both on each call, from the table below. The Agent tool sets `effort` only when instructions ask for it, and this skill asks for it.

To see what a call would run on, run:

`sh "${CLAUDE_PLUGIN_ROOT}/scripts/model-router.sh" --data-dir "${CLAUDE_PLUGIN_DATA}" explain --routing-mode='${user_config.routing_mode}' --max-tier='${user_config.max_tier}' --min-tier='${user_config.min_tier}' --verify-gate='${user_config.verify_gate}' --session-check='${user_config.session_check}' --delegation='${user_config.delegation}' --session-family='${user_config.session_family}' --session-id='${CLAUDE_SESSION_ID}'`

Add `--agent <name>`, `--model <model>` or `--effort <effort>` for a call that names them.

## Which model and effort fit the work

Judge the work by whether it has a check to run (tests, a recompute, a reread against the brief) and how open-ended it is. A contract and a code change can sit on the same row.

| Work | `model` | `effort` | For example |
| :- | :- | :- | :- |
| Finding, reading and listing, where a wrong answer is easy to spot | `haiku` | `medium` | the files that import a module, the open invoices in a sheet, the dates in a letter |
| Writing and fixing code, figures and documents to a brief that settles the approach | `sonnet` | `medium` | a function to its spec, a bug fixed against a failing test, a refactor inside one module, a contract summarized, an email drafted from an outline |
| A judgment call with an open approach or no check to run: a design, a review, a rewrite | `opus` | `high` | two designs compared, a diff reviewed for security, a bug's cause with no reproduction, a slow report rewritten for speed |

From an Opus session a first run that names `opus` runs on Sonnet unless it is a review or a design: `model-router:reviewer`, `model-router:architect`, an agent whose name says so, or a `description` that starts with "Review" or "Design".

`fable` has no row: it is for the session itself. A subagent runs on it when a redo climbs there, a rule sets its level, or the call names it.

The policy above lists the role agents' own models. A call that names no `model` runs on its agent's own model, so name one when the work needs a different level. Under `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` a `model` on a call has no effect, so name only `effort`.

## How to split the work

- Hand off whatever takes more than two tool calls (a search or a read across files, a change, a long check), and keep the plan, the briefs and the answer. One agent takes a job that is one chain of steps. A job in parts gets one agent per part.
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

When the user asked which model to use or why one was used, answer with the row of the table the work fits, the model and effort it gives, and what `explain` says the call runs on. Otherwise go straight to delegating.
