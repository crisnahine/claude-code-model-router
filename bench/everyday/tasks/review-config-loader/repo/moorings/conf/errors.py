"""What goes wrong with a configuration. Services catch some of these by their second parent."""


class ConfigError(Exception):
    """A mistake in a file or in a variable, and the parent of the others."""


class MissingKey(ConfigError, KeyError):
    """A key that isn't set, where one is needed."""

    def __str__(self):  # a KeyError would put the message in quotes
        return str(self.args[0])


class BadValue(ConfigError, ValueError):
    """A text that isn't of the kind that the code asked for."""


class FileProblem(ConfigError, OSError):
    """A file that has to be there and can't be read."""
