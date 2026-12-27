#!/bin/bash
# run.sh STEP: a trial or a proof of a build of Model Router against plain sessions, all started alike from a settings file.
# RULES.md has the rules, fixed before the first paid run. conf.py names the use, the sides, the tasks and the numbers.
#   prove   proves every step with a stand-in for claude and with the real one on a made-up API, with sides, tasks and numbers of the proofs' own. It freezes nothing. Costs nothing.
#   free    refuses while conf.py has a blank. Then it copies the builds and the tasks, proves all of the above and the choice itself, and freezes it. Costs nothing.
#   main    the runs
#   read    the reading so far: in a trial over the complete rounds, in a proof nothing by side before `main` is closed
#   pause   `main` finishes the runs at work, starts no other and ends; `main` then goes on where it was
#   left    the money
#   odds    how often the rules are wrong with the numbers of conf.py, on made-up runs: for choosing them. Costs nothing
#   odds_seen  the same for a proof, on studies drawn from the published runs of bench/everyday: RULES.md has what it printed. Costs nothing
# The same command goes on where it stopped, after a limit, a kill or a restart. `main` needs CLAUDE_CODE_OAUTH_TOKEN; no token file is read.
F=$(cd "$(dirname "$0")" && pwd)
export REAL_OUT=${REAL_OUT:-$(python3 -B "$F/conf.py")}
case $1 in
  prove) exec python3 -B "$F/prove.py" prove ;;
  free|main)
    python3 -B "$F/conf.py" full || exit 1  # before a folder is made
    mkdir -p "$REAL_OUT"  # two starts at once could each start a run on the same last dollars, or pass the processes side by side
    [ -n "$REAL_LOCKED" ] || exec env REAL_LOCKED=1 lockf -k -t 0 "$REAL_OUT/lock" bash "$0" "$@"
    [ "$1" != free ] || exec python3 -B "$F/prove.py" free
    exec ${REAL_AWAKE-caffeinate -i} python3 -B "$F/step.py" "$1" ;;
  left|settle|pause) exec python3 -B "$F/step.py" "$1" ;;
  read) exec python3 -B "$F/read.py" ;;
  odds) shift; exec python3 -B "$F/odds.py" "$@" ;;
  odds_seen) shift; exec python3 -B "$F/odds_seen.py" "$@" ;;
  *) sed -n '2,12p' "$0"; exit 1 ;;
esac
