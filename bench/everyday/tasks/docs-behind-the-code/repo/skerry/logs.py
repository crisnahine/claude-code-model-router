"""Set up logging from the settings."""
import json
import logging
import logging.handlers
import sys

# With log.rotate = size, a file is closed once it holds this much.
FULL = 64 * 1024 * 1024


class JsonLines(logging.Formatter):
    def format(self, record):
        line = {"time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname.lower(),
                "message": record.getMessage()}
        line.update(getattr(record, "fields", {}))
        if record.exc_info:
            line["error"] = self.formatException(record.exc_info)
        return json.dumps(line, ensure_ascii=False)


PLAIN = "%(asctime)s %(levelname)-7s %(message)s"


def handler(settings):
    """Where the lines go. Without a file they go to standard error, and whoever started Skerry keeps them."""
    path, keep = settings["log.path"], settings["log.keep"]
    if not path:
        return logging.StreamHandler(sys.stderr)
    if settings["log.rotate"] == "daily":
        return logging.handlers.TimedRotatingFileHandler(path, when="midnight", backupCount=keep, delay=True)
    if settings["log.rotate"] == "size":
        return logging.handlers.RotatingFileHandler(path, maxBytes=FULL, backupCount=keep, delay=True)
    return logging.FileHandler(path, delay=True)


def setup(settings):
    log = logging.getLogger("skerry")
    for old in list(log.handlers):
        log.removeHandler(old)
        old.close()
    new = handler(settings)
    new.setFormatter(JsonLines() if settings["log.format"] == "json" else logging.Formatter(PLAIN))
    log.addHandler(new)
    log.setLevel(settings["log.level"].upper())
    log.propagate = False
    return log
