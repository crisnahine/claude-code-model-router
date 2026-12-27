#!/bin/bash
# run.sh STEP: is Sonnet 5.6 as right as Opus 5.6 on an ordinary prompt late in a long conversation?
# RULES.md has the rule, fixed before the first paid run. conf.py names the tasks, the bases and the ceiling.
#   free    copies the tasks, proves every step with stand-ins for claude and for the API, and freezes rule, code and tasks. Costs nothing.
#   main    makes the two bases and resumes each with ten prompts, on Sonnet and on Opus: 40 runs
#   more    only after one miss: Sonnet once more on every pair
#   read    the reading. Nothing by model before all 40 runs are in
#   left    the money
# The same command goes on where it stopped, after a limit, a kill or a restart. main and more need CLAUDE_CODE_OAUTH_TOKEN; no token file is read.
F=$(cd "$(dirname "$0")" && pwd)
export REAL_OUT=${REAL_OUT:-$HOME/.config/model-router-bench/results/2026-12-27-late}
case $1 in
  free|main|more)
    mkdir -p "$REAL_OUT"  # two starts at once could each start a run on the same last dollars, or in the same folder
    [ -n "$REAL_LOCKED" ] || exec env REAL_LOCKED=1 lockf -k -t 0 "$REAL_OUT/lock" bash "$0" "$@"
    [ "$1" != free ] || exec nice -n 15 python3 -B "$F/prove.py" free
    exec ${REAL_AWAKE-caffeinate -i} python3 -B "$F/step.py" "$1" ;;
  left|settle) exec python3 -B "$F/step.py" "$1" ;;
  read) exec python3 -B "$F/read.py" ;;
  *) sed -n '2,9p' "$0"; exit 1 ;;
esac
