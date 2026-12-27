#!/bin/bash
# run.sh STEP: plain Claude Code and Model Router, each in a Fable 5.2 session and in an Opus 5.6 session at medium, on work that starts agents, cost counted until the work is solved.
# RULES.md has the rule, fixed before the first paid run. conf.py names the plugin's commit, the tasks and the ceilings.
#   free    copies the plugin and the tasks at that commit, proves every step with a stand-in for claude and one with the real one on a made-up API, and freezes all of it. Costs nothing.
#   gate    about $7    does the command start agents on all four sides, does a follow-up mend the work
#   main    about $330  every task once on all four sides
#   again               the tasks that one side alone solved, twice more
#   read    the reading so far. Nothing by side before `main` is closed
#   pause   the step at work finishes its runs, starts no other and ends; the same step then goes on where it was
#   left    the money
#   publish CLONE  once `again` is over: writes the page and bench/agents/ in a clean clone of the repository, and commits nothing
#   judged CLONE   on the day of the release: whether the round was won, the lines that its page needs for tools/won.py --renew, and whether that build's guide is still the one in CLONE
# The same command goes on where it stopped, after a limit, a kill or a restart. Paid steps need CLAUDE_CODE_OAUTH_TOKEN; no token file is read.
F=$(cd "$(dirname "$0")" && pwd)
export REAL_OUT=${REAL_OUT:-$(python3 -B "$F/conf.py")}
case $1 in
  free|gate|main|again)
    mkdir -p "$REAL_OUT"  # two steps at once could each start a run on the same last dollars, or pass the processes side by side
    [ -n "$REAL_LOCKED" ] || exec env REAL_LOCKED=1 lockf -k -t 0 "$REAL_OUT/lock" bash "$0" "$@"
    [ "$1" != free ] || exec python3 -B "$F/prove.py" free
    exec ${REAL_AWAKE-caffeinate -i} python3 -B "$F/step.py" "$1" ;;
  left|settle|pause) exec python3 -B "$F/step.py" "$1" ;;
  read) exec python3 -B "$F/read.py" ;;
  publish) shift; exec python3 -B "$F/publish.py" "$REAL_OUT" "$@" ;;
  judged) shift; exec python3 -B "$F/judged.py" "$@" ;;
  *) sed -n '2,14p' "$0"; exit 1 ;;
esac
