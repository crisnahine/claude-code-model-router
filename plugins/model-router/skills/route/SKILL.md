---
name: route
description: Says which model fits a task, how to brief and split it, and when to redo.
argument-hint: "[task description]"
disable-model-invocation: true
---

# How this task would be routed

## Task

$ARGUMENTS

## Current policy

Model Router adds its policy beside this prompt, under the line "Model Router's policy here": the limits, what each agent runs on when its call names no model, what a rule's level does, and the guide for choosing a model. Go by it, since the user's own settings can move it. With no such text beside this prompt, Model Router hasn't said what it does in this session: say so, and go by the table below.

## Which model fits the work

If the user, `CLAUDE.md`, a skill or the agent's file names a model, use that one. Otherwise judge the work by what settles it, the files, written rules and a clear brief or somebody's judgment, and not by its size. Work that fits neither of the first two rows belongs in the last. Where you would name a cheaper model without this table, name that one, but not for the work in the last row, and never `haiku` for a list that must be complete.

| Work | `model` on the call | For example |
| :- | :- | :- |
| To find one thing, read out what plainly stands in a few files or pages, or run checks and report what they print | `haiku` | where a setting is read, the total on an invoice, a test run with what failed |
| To find or list every one of something, apply written rules to records or settings, sort by given criteria, answer what given files settle, check a worked-out answer, figure or quote against the files it came from, or write, move or fix something to a brief that settles the approach (for a fix, the cause too), where tests or a comparison would show a fault | `sonnet` | invoices checked against a price list, requests sorted into queues, a question answered from a folder of notes, a function to its spec, a bug fixed whose cause is known, a library upgrade by its notes |
| A design or review and each part of one (a search for defects too, however mechanical, and whether a finding is real), open research, a cause nobody has found (even behind a failing test), a test suite that must catch faults nobody has seen yet, security or concurrency work, and any judgment that no written rule or brief settles, such as a build whose approach is open | none, on an agent type with no model of its own such as `general-purpose`, so it runs on this session's model | two designs compared, a diff reviewed for security, a test suite that later rewrites must pass (not the tests that come with a fix or a feature), a failing test nobody can explain, a lock changed, advice on a contract |

The built-in Explore runs on `haiku`, so give it nothing of the last row and no list that must be complete. In a Fable session, name `opus` for the last row, and leave `model` out only for work that one agent carries for hours by itself. Name an `effort` only when the user asks for one: Claude Code gives each agent the effort that fits its model.

## What the router does with a call

While routing is on:

- It keeps the model a call names, inside the user's limits. The user's own rule for the agent comes before that name, and so does a stronger model in the agent's own file, unless the user's own words asked for the model.
- With no model on the call, the agent runs on its file's model, else on `CLAUDE_CODE_SUBAGENT_MODEL`, else on this session's own. That variable leaves out the built-in Explore, Plan, web-fetch, claude-code-guide and statusline-setup. Explore, which only finds, runs on `haiku` where that is a current one.
- It sets an effort only on a redo and by what `model-router.json` says. Where nobody chose one, an agent takes over at most `high` from the session, or what `agent_effort` in the user's `model-router.json` says. It never reads the brief to choose a model or an effort.
- Under `CLAUDE_CODE_SUBAGENT_MODEL_FORCE` every agent runs on one model, whatever a call names.

`/model-router explain` shows the user what one call would run on and why, with `--agent <name>`, `--model <model>` or `--effort <effort>` for what the call names. It is the user's command and not a tool, so name it, with those flags filled in, when the user wants the exact answer for a call.

## How to split the work

- Hand off work that reads a lot for a short answer, parts that don't need each other, and finished work that needs a fresh look. A small change, or steps that each build on the last, is quicker in the session itself, which keeps the plan, the briefs and the answer. A job in parts gets one agent per part.
- Split into independent pieces and start them in one message so they run in parallel, when they don't touch the same files.
- On long work, have each agent write its result to a file and reply with the path and a short summary, so the result survives a long conversation. The next agent or the reviewer reads it from that path.
- Use the agent that fits the work, from any plugin or the project. When none fits, the role agents in the policy above cover search, build, verify, plan and review.
- For AI models, clear instructions are the exact key to unlocking their potential, and the agent starts without your context, so its brief carries the objective and what done looks like, the output to report and its shape, the files, documents, pages or commands to use, the boundaries (what is out of scope, what not to change, any rule to keep), and how to verify the result, with the check it ran and its output in the report.
- Have code changes verified, and reviewed when they are risky or cross-module. `model-router:reviewer` can't run git, so it reads the change from a diff file the brief names, such as one `git diff HEAD > review.diff` wrote. It leaves out files Git doesn't track yet, so the brief names each new file too. Other work gets a check that fits it, such as figures recomputed or a document read against the request.

## Redo or continue

- Mark a redo only when a check failed or the report shows a gap, such as a part left out or no output from the check it was asked to run. Put "Redo:" in front of the same `description`, on the same agent, so the redo is found however its brief is rewritten. Workflow stages are never redone.
- Name no `model` on a redo. After a run on a weaker model than this session's it runs on this session's own, in a Fable session on `opus` first. After one on either it gets one `effort` step more. From `xhigh` on Opus, and from `medium` on Sonnet or Haiku, it goes to the next stronger model instead, but only in a Fable session or where the user's `max_tier` names a stronger one. A redo that names a stronger model than that run's runs on it as named, unless the user's rule sets the agent's model. One that names the model the user asked for always does, within their limits.
- The run it redoes is the one of the same agent and `description` that finished in this session in the last 30 minutes. With none on record, the redo climbs from what the call would run on unmarked.
- Continue a run cut short by its turn limit or an API error with `SendMessage` to its agent ID, which keeps its history. Don't send it again.

## Output

When the user asked which model to use or why one was used, answer with the row of the table the work fits, the model it gives, and any limit or rule in the policy that moves the call off it. Otherwise go straight to delegating.
