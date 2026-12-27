#!/bin/bash
# continue.sh: waits for the lock that `main` holds, and goes on with the higher ceiling of AMENDMENT-1.md only if the old one ended it.
F=$HOME/.config/model-router-bench/results/2026-12-26-fable; unset REAL_OUT REAL_AMENDS
[ -n "$HAS_LOCK" ] || exec env HAS_LOCK=1 lockf -k "$F/lock" bash "$F/continue.sh"
cd "$F/code"; why=$(python3 -B -c 'import step; print("whole" if not step.lacking("main") else "ceiling" if step.closed("main") else "other")')
[ "$why" = ceiling ] || { echo "main ended, and not by its ceiling: $why"; exit 0; }
echo "the old ceiling holds no more task: going on with the new one"; exec caffeinate -i python3 -B "$F/amended.py" main
