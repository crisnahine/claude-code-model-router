"""A stand-in logger for the notify tests."""


class RecordingLog:
    """Takes the calls a legacy_log logger would and keeps every one."""

    SEVERE = ("ERROR", "FATAL")

    def __init__(self):
        self.records = []

    def emit(self, level, message):
        self.records.append((level, message))

    def count(self):
        """How many calls were made."""
        return len(self.records)

    def severe(self):
        """How many calls were at error level."""
        return sum(level in self.SEVERE for level, _ in self.records)

    def mentions(self, text):
        """Whether any call carried text."""
        return any(text in message for _, message in self.records)
