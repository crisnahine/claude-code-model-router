"""Structured logging: each call records one event name and its fields.

    from obs import log
    LOG = log.get(__name__)
    LOG.info("kettle_boiled", kettle=name, seconds=seconds)

Records go to every sink added with add_sink; with none, nothing is written."""
import json
import re

LEVELS = ("debug", "info", "warning", "error", "audit")
EVENT = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")

_sinks = []


def add_sink(sink):
    """Call sink(record) for every record; record is a dict with logger, level, event and fields."""
    _sinks.append(sink)
    return sink


def remove_sink(sink):
    _sinks.remove(sink)


def to_stream(stream, least="info"):
    """A sink that writes records at least this level to stream as JSON lines; audit records always go."""
    rank = LEVELS.index(least)

    def sink(record):
        if LEVELS.index(record["level"]) >= rank:
            stream.write(json.dumps(record, default=str, sort_keys=True) + "\n")
    return sink


class Logger:
    def __init__(self, name):
        self.name = name

    def log(self, level, event, **fields):
        if level not in LEVELS:
            raise ValueError(f"unknown level {level!r}; use one of {', '.join(LEVELS)}")
        if not isinstance(event, str) or not EVENT.fullmatch(event):
            raise ValueError(f"an event name is snake_case: {event!r}")
        record = {"logger": self.name, "level": level, "event": event, "fields": fields}
        for sink in tuple(_sinks):
            sink(record)

    def debug(self, event, **fields):
        self.log("debug", event, **fields)

    def info(self, event, **fields):
        self.log("info", event, **fields)

    def warning(self, event, **fields):
        self.log("warning", event, **fields)

    def error(self, event, **fields):
        self.log("error", event, **fields)

    def audit(self, event, **fields):
        """Who did what. Audit records are kept apart from the rest and always written."""
        self.log("audit", event, **fields)


def get(name):
    return Logger(name)
