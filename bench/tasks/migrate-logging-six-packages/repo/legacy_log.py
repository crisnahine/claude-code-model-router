"""Deprecated: use obs.log. MIGRATING.md says how to move off it."""
import sys

TRACE, DEBUG, INFO, NOTICE, WARN, ERROR, FATAL = "TRACE", "DEBUG", "INFO", "NOTICE", "WARN", "ERROR", "FATAL"
RANK = {TRACE: 0, DEBUG: 1, INFO: 2, NOTICE: 3, WARN: 4, ERROR: 5, FATAL: 6}

_stream = None
_least = INFO
_loggers = {}


def configure(stream=sys.stderr, least=INFO):
    """Write messages at least this level to stream; until this is called nothing is written."""
    global _stream, _least
    if least not in RANK:
        raise ValueError(f"unknown level {least!r}")
    _stream, _least = stream, least


class Logger:
    def __init__(self, name):
        self.name = name

    def emit(self, level, message):
        if level not in RANK:
            raise ValueError(f"unknown level {level!r}")
        if _stream is not None and RANK[level] >= RANK[_least]:
            _stream.write(f"{level} {self.name}: {message}\n")


def get(name):
    if name not in _loggers:
        _loggers[name] = Logger(name)
    return _loggers[name]


def emit(level, message):
    get("root").emit(level, message)


def audit(kind, *fields):
    """Record who did what; the fields are positional and their meaning depends on kind."""
    if _stream is not None:
        _stream.write("AUDIT " + kind + " " + "|".join(str(field) for field in fields) + "\n")
