#!/bin/bash
# run.sh STEP: plain Claude Code and Model Router, each in a Fable 5.2 session at medium and at xhigh, cost counted until the work is solved.
# RULES.md has the rule, fixed before the first paid run. conf.py names the plugin's commit, the tasks and the ceilings.
#   free    copies the plugin and the tasks at that commit, proves every step with a stand-in for claude, and freezes all of it. Costs nothing.
#   gate    $14   does the command start agents in both arms, does a follow-up mend the work, what does xhigh cost
#   main    $760  every task once in all four arms
#   again         the tasks that one side alone solved, twice more
#   read    the reading so far. Nothing by arm before `main` is closed
#   left    the money
# The same command goes on where it stopped, after a limit, a kill or a restart. Paid steps need CLAUDE_CODE_OAUTH_TOKEN; no token file is read.
F=$(cd "$(dirname "$0")" && pwd)
export REAL_OUT=${REAL_OUT:-$HOME/.config/model-router-bench/results/2026-12-26-fable}
case $1 in
  free|gate|levels|main|again)
    mkdir -p "$REAL_OUT"  # two steps at once could each start a run on the same last dollars, or pass three processes
    [ -n "$REAL_LOCKED" ] || exec env REAL_LOCKED=1 lockf -k -t 0 "$REAL_OUT/lock" bash "$0" "$@"
    [ "$1" != free ] || exec python3 -B "$F/prove.py" free
    exec ${REAL_AWAKE-caffeinate -i} python3 -B "$F/step.py" "$1" ;;
  left|settle) exec python3 -B "$F/step.py" "$1" ;;
  read) exec python3 -B "$F/read.py" ;;
  *) sed -n '2,12p' "$0"; exit 1 ;;
esac
