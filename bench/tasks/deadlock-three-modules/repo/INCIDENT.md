# Scheduler hang on the batch tier

Twice this month the batch tier stopped taking work for good: no job was claimed, completed or reaped until we restarted the
process. It showed up about once in 30 deploy windows, always while a worker was timing out, and never in the test suite.
The first time we restarted and moved on. The second time we got a thread dump before the restart (`faulthandler`, trimmed).

```
Thread 0x00007f3a5c7fe700 (most recent call first):
  File "/usr/lib/python3.9/threading.py", line 1167 in acquire
  File "jobsched/registry.py", line 49 in release
  File "jobsched/queue_store.py", line 89 in fail
  File "jobsched/scheduler.py", line 30 in fail
  File "batch/runner.py", line 212 in finish_job
  File "batch/runner.py", line 140 in run_loop

Thread 0x00007f3a5cffe700 (most recent call first):
  File "/usr/lib/python3.9/threading.py", line 1167 in acquire
  File "jobsched/queue_store.py", line 95 in requeue
  File "jobsched/registry.py", line 70 in reap
  File "jobsched/scheduler.py", line 59 in reap
  File "batch/runner.py", line 98 in reaper_loop
```

Both threads were in `acquire` with no timeout and stayed there until the restart. Everything else piled up behind them: the
other workers' threads were all waiting on one of the same two locks.

What we know:

- The runner has one reaper thread and one thread per worker, all calling into `Scheduler`.
- The reaper runs every 10 seconds. Most runs find no worker to drop.
- A worker is dropped when it has not reported for `WORKER_TTL` seconds. That happens a few times a day.
- Our own fix attempt for the first hang was to shorten the reaper interval. It made the hang more likely, not less.

The batch tier also runs other job kinds on queues that have nothing to do with each other (`ingest`, `export`, `billing`).
During the second hang the `export` and `billing` queues stopped too, which they should not do when `ingest` is stuck.

## What we want

Fix the scheduler so that:

- no sequence of calls from the runner's threads can hang it;
- jobs on different queues never wait for each other;
- `test_scheduler.py` keeps passing as it is, and every public method of `Scheduler` keeps its signature and its result.
