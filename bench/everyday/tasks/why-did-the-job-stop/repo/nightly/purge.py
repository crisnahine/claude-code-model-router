"""Deletes feed files from the archive when they are old enough."""
import datetime as dt

from . import AREAS


def run_purge(run, conf):
    limit = run.today - dt.timedelta(days=conf.keep_days)
    deleted = 0
    for area in AREAS:
        for path in sorted((conf.archive / area).glob("*.csv")):
            if dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc).date() < limit:
                path.unlink()
                deleted += 1
    run.info(f"feed files deleted from the archive: {deleted}")
