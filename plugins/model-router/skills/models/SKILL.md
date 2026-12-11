---
name: models
description: Shows which Claude models Model Router can route to here, what each last ran as, and which the cap, the floor, a block or a route-around leaves out.
argument-hint: "[reset]"
disable-model-invocation: true
allowed-tools:
  - Bash(sh "${CLAUDE_PLUGIN_ROOT}/scripts/model-router.sh" --data-dir "${CLAUDE_PLUGIN_DATA}" models *)
---

# Models in use

```!
sh "${CLAUDE_PLUGIN_ROOT}/scripts/model-router.sh" --data-dir "${CLAUDE_PLUGIN_DATA}" models --routing-mode='${user_config.routing_mode}' --max-tier='${user_config.max_tier}' --min-tier='${user_config.min_tier}' --verify-gate='${user_config.verify_gate}' --session-check='${user_config.session_check}' --delegation='${user_config.delegation}' --session-family='${user_config.session_family}' --session-id='${CLAUDE_SESSION_ID}' --words-from-stdin <<'MODEL_ROUTER_WORDS_END_5f1d2c9e'
$ARGUMENTS
MODEL_ROUTER_WORDS_END_5f1d2c9e
```

Show the output above. "Last ran as" is the model Claude Code reported for the most recent agent on that model. With `reset` as the argument, the first line says what was cleared, or what was left and why. `reset` is for a model marked "routed around" that should be tried again now.

If a model is routed around, explain in one line what that means: calls that would have used it go to the strongest usable model under it, or to the next one up when nothing under it is usable, until it is tried again a day later.
