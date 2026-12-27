# Operations

## The night

The server's clock is set to UTC, and so are the hours given here. Cron starts `admin night` at 22:00. It runs the jobs
one after the other, as `jobs/runner.py` lists them: `mirror`, `purge`, then `checks`. A job that fails is logged, and
the next one runs all the same.

The library opens its network to the public at 5:00. By then everything has to be quiet, so a job that may take long
looks at the clock and ends in time. It finishes the file that it is at and leaves the rest for the next night.

## Running a job again

Any job can be started again by hand, also in the same night. The second run does no harm, and it does the rest of what
the first one didn't get to.

## Disks

The deliveries of the evening run from the same disks as the checks. Jobs that read many files wait a moment after each,
`config.PAUSE`. It looks like nothing, but without it the reading room was slow all evening in the trial.
