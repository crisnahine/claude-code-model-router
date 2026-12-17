"""noop: does nothing; used to exercise the scheduler."""
KIND = "noop"
SAMPLE = {}


def run(sched, job):
    return {"kind": KIND}
