"""Runs the jobs of the night one after the other."""
from strongroom import events
from strongroom.jobs import checks, mirror, purge

JOBS = (("mirror", mirror.run), ("purge", purge.run), ("checks", checks.run))


def run(conn):
    """Returns the names of the jobs that failed. One that fails doesn't keep the next from running."""
    failed = []
    for name, job in JOBS:
        try:
            job(conn)
        except Exception as error:  # whatever it is, it goes into the log
            events.log(conn, "job failed", note=f"{name}: {type(error).__name__}")
            failed.append(name)
        else:
            events.log(conn, "job done", note=name)
    return failed
