"""The import of an area: loads the feed files that have come in, in the order of their numbers."""
from . import feeds
from .load import load_readings
from .meters import of_area
from .parse import read_feed
from .runlog import Stopped


def run_import(con, run, area, conf):
    feeds.take_in(con, conf.inbox, area)
    queue = feeds.waiting(con, area)
    if not queue:
        run.info("no feed file has come in")
    for place, feed in enumerate(queue):
        behind = len(queue) - place - 1
        if feed.status == "parked":
            run.info(f"{feed.name} is parked, {behind} more behind it, nothing to load")
            return
        last = feeds.last_loaded(con, area)
        if last is not None and feed.number != last + 1:
            run.info(f"{feed.name} waits for {area}-{last + 1:04d}.csv, which hasn't come in")
            return
        load_file(con, run, area, conf, feed)


def load_file(con, run, area, conf, feed):
    attempt = feeds.begin_attempt(con, feed)
    path = conf.inbox / area / feed.name
    meters = of_area(con, area)
    contents = read_feed(path, meters)
    run.info(f"{feed.name}: attempt {attempt} of {conf.attempts}")
    for line, why in contents.turned_down:
        run.warn(f"{feed.name}: line {line} turned down: {why}")
    try:
        load_readings(con, run, feed, contents.readings, meters, conf.batch_size)
    except Stopped:
        if attempt >= conf.attempts:
            feeds.set_status(con, feed, "parked")
            run.warn(f"{feed.name}: parked after {attempt} attempts")
        raise
    feeds.set_status(con, feed, "loaded")
    (conf.archive / area).mkdir(parents=True, exist_ok=True)
    path.replace(conf.archive / area / feed.name)
    run.info(f"{feed.name}: loaded, moved to the archive")
