"""A stand-in logger for the notify tests."""


class RecordingLog:
    """Takes the calls an obs.log logger would and keeps every one."""

    def __init__(self):
        self.records = []

    def log(self, level, event, **fields):
        self.emit(level, event, fields)

    def emit(self, level, event, fields):
        self.records.append((level, event, fields))

    def debug(self, event, **fields):
        self.log("debug", event, **fields)

    def info(self, event, **fields):
        self.log("info", event, **fields)

    def warning(self, event, **fields):
        self.log("warning", event, **fields)

    def error(self, event, **fields):
        self.log("error", event, **fields)

    def audit(self, event, **fields):
        self.log("audit", event, **fields)

    def count(self):
        """How many calls were made."""
        return len(self.records)

    def severe(self):
        """How many calls were at error level."""
        return sum(level == "error" for level, _, _ in self.records)

    def mentions(self, text):
        """Whether any call carried text."""
        return any(text in event or any(text in str(value) for value in fields.values())
                   for _, event, fields in self.records)
