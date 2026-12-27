#!/usr/bin/env bash
# run.sh JOB [VARIABLE=value ...]
# Starts a job of this folder with the variables of production. Those that follow the name are for this job alone, and win.
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
job=${1:?which job?}
shift

set -a
. "$root/deploy/production.env"
set +a
for pair in "$@"; do
    [[ $pair == *=* ]] || { echo "run.sh: $pair isn't VARIABLE=value" >&2; exit 2; }
    export "${pair?}"
done

# One at a time. A job that is still at it from yesterday may finish.
exec 9> "/run/lock/ink-$job"
flock -n 9 || { echo "run.sh: $job is still running" >&2; exit 0; }

cd "$root"
name=${job//-/_}
if [[ -f jobs/$name.sh ]]; then
    exec bash "jobs/$name.sh"
fi
exec python3 -m "jobs.$name"
