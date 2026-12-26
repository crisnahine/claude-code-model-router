class DaybookError(Exception):
    """A command can't do its work: the text is for the person who typed it."""


class BadData(DaybookError):
    """A file in the data folder doesn't fit docs/data-format.md."""

    def __init__(self, path, line, what):
        super().__init__(f"{path}, line {line}: {what}" if line else f"{path}: {what}")
        self.path, self.line, self.what = path, line, what
