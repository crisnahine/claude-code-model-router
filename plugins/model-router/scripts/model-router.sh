#!/bin/sh
# Runs model-router.py for hooks and skills on the first working Python 3.9+ on PATH (87: too old, try the next);
# with none it exits 0. A hook's own error exits 1, never 2, since 2 blocks the tool call, prompt or stop.
# The two hooks that start an agent or a skill refuse instead when max_tier or min_tier is set and Python can't answer,
# since nothing else holds those limits then. Those two and user-prompt (which blocks a typed skill) refuse when the check
# hasn't finished by `deadline` seconds: Claude Code drops a timed-out hook's output and lets the call run. The timer is a
# separate process, since a call that holds Python's interpreter lock starves a timer inside Python.
# -I: a repository's settings can set PYTHONPATH or PYTHONHOME for hooks, which must not load code here.
dir=$(dirname "$0")
hook=
# The command is the first argument after --data-dir; a hook name later on, as in `explain ... stop`, is text.
cmd=$1
case "$cmd" in
  --data-dir) cmd=${3-} ;;
  --data-dir=*) cmd=${2-} ;;
esac
case "$cmd" in
  session-start|user-prompt|post-edit|agent-failed|agent-started|agent-stopped|handing-back|stop|pre-agent|pre-skill|post-agent|post-workflow|model-switch|mod-start|mod-delegate|mod-spawn|mod-usage|mod-status|mod-check|mod-end)
    hook=1 ;;
esac
held=
case "$cmd" in pre-agent|pre-skill) held=1 ;; esac
watch=$held
[ "$cmd" = user-prompt ] && watch=1
# Seconds a watched hook may run when a limit is set. The hooks.json timeouts are 10 for the two PreToolUse hooks
# and 8 for user-prompt, so the deadline has to leave user-prompt a second.
deadline=6
nl='
'
# Whether the user set max_tier or min_tier, and routing is on: only then does a failed hook refuse.
limited() {
  [ "$(printf %s "${CLAUDE_PLUGIN_OPTION_ROUTING_MODE-}" | tr 'A-Z' 'a-z')" = off ] && return 1
  for tier in "${CLAUDE_PLUGIN_OPTION_MAX_TIER-}" "${CLAUDE_PLUGIN_OPTION_MIN_TIER-}"; do
    case $(printf %s "$tier" | tr 'A-Z' 'a-z') in haiku|sonnet|opus|fable) return 0 ;; esac
  done
  return 1
}
refuse() {
  printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"Model Router needs Python 3.9 or later on PATH to hold the max_tier or min_tier you set, so this agent or skill can'"'"'t start. Ask the user to install Python, or to set max_tier and min_tier to none in /config."}}'
}
timed_out() {
  if [ "$cmd" = user-prompt ]; then
    printf '%s\n' '{"decision":"block","reason":"Model Router could not finish checking this prompt against the max_tier or min_tier you set in time, so it was not sent. Send it again, or set max_tier and min_tier to none in /config."}'
    return
  fi
  printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"Model Router could not finish checking this agent or skill against the max_tier or min_tier you set in time, so it can'"'"'t start. Try the call again, or set max_tier and min_tier to none in /config."}}'
}
# Runs the hook in the background beside a timer that kills it at the deadline, and prints its output, then a line with its
# exit code and the timer's: 0 when the timer fired. The timer holds no pipe, so the output ends when the hook does.
timed() {
  "$py" -I "$dir/model-router.py" "$@" <&3 &
  job=$!
  (exec >/dev/null 2>&1 <&- 3<&-; sleep "$deadline"; kill -9 "$job") &
  timer=$!
  wait "$job" 2>/dev/null
  code=$?
  kill "$timer" 2>/dev/null
  wait "$timer" 2>/dev/null
  printf '%s%s %s' "$nl" "$code" "$?"
}
watched=
if [ -n "$watch" ] && limited; then
  exec 3<&0
  watched=1
fi
out=
for py in python3 python; do
  if command -v "$py" >/dev/null 2>&1; then
    if [ -n "$watched" ]; then
      res=$(timed "$@")
      status=${res##*"$nl"}
      out=${res%"$nl"*}
      while [ "${out%"$nl"}" != "$out" ]; do out=${out%"$nl"}; done
      code=${status% *}
      [ "${status#* }" = 0 ] && { timed_out; exit 0; }
      [ -n "$out" ] && printf '%s\n' "$out"
    elif [ -n "$held" ]; then
      out=$("$py" -I "$dir/model-router.py" "$@")
      code=$?
      [ -n "$out" ] && printf '%s\n' "$out"
    else
      "$py" -I "$dir/model-router.py" "$@"
      code=$?
    fi
    [ "$code" -eq 0 ] && exit 0
    if [ "$code" -ne 87 ] && "$py" -I -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
      [ -n "$held" ] && [ -z "$out" ] && limited && { refuse; exit 0; }
      [ -n "$hook" ] && exit 1
      exit "$code"
    fi
  fi
done
if [ -n "$hook" ]; then
  [ -t 0 ] || cat >/dev/null
  [ -n "$held" ] && limited && refuse
else
  echo "(Model Router's helper needs Python 3.9 or later on PATH, so this information is unavailable.)"
fi
exit 0
