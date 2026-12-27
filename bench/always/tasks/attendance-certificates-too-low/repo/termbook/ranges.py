"""Runs of days. A run is anything that has a `first` and a `last` day, and both belong to it."""
from bisect import bisect_right

from .days import ONE


def joined(runs, join):
    """The runs by their first day. Those that overlap, or follow each other without a day between them, are made into one
    by `join(earlier, later)`."""
    out = []
    for run in sorted(runs, key=lambda run: (run.first, run.last)):
        if out and run.first <= out[-1].last + ONE:
            out[-1] = join(out[-1], run)
        else:
            out.append(run)
    return out


def covering(runs, day):
    """The run that has this day in it, or None. The runs must be in order and apart from each other."""
    at = bisect_right([run.first for run in runs], day) - 1
    return runs[at] if at >= 0 and day <= runs[at].last else None


def between(runs, first, last):
    """What is left of the days from `first` to `last` without the runs, as pairs of first and last day. The runs must be
    in order and apart from each other."""
    out = []
    for run in runs:
        if run.last < first or run.first > last:
            continue
        if run.first > first:
            out.append((first, run.first - ONE))
        first = run.last + ONE
    if first <= last:
        out.append((first, last))
    return out
