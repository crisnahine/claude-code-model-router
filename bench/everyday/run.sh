#!/bin/bash
# run.sh STEP: everyday requests, typed plainly, in an Opus 5.6 session without and with Model Router and in a Sonnet 5.6 session. Cost counted until the work is solved.
# RULES.md has the rule, fixed before the first paid run. conf.py names the plugin's commit, the tasks and the ceiling.
#   free    copies the plugin and the tasks, proves every step with a stand-in for claude, and freezes all of it. Costs nothing.
#   main    every task in all three arms, six times
#   read    the reading so far. Nothing by arm before `main` is closed
#   left    the money
# The same command goes on where it stopped, after a limit, a kill or a restart. `main` needs CLAUDE_CODE_OAUTH_TOKEN; no token file is read.
F=$(cd "$(dirname "$0")" && pwd)
export REAL_OUT=${REAL_OUT:-$HOME/.config/model-router-bench/results/2026-12-27-everyday}
case $1 in
  free|main)
    mkdir -p "$REAL_OUT"  # two starts at once could each start a run on the same last dollars, or pass the processes side by side
    [ -n "$REAL_LOCKED" ] || exec env REAL_LOCKED=1 lockf -k -t 0 "$REAL_OUT/lock" bash "$0" "$@"
    [ "$1" != free ] || exec python3 -B "$F/prove.py" free
    exec ${REAL_AWAKE-caffeinate -i} python3 -B "$F/step.py" "$1" ;;
  left|settle) exec python3 -B "$F/step.py" "$1" ;;
  read) exec python3 -B "$F/read.py" ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
