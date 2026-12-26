"""Names that the config file had in earlier releases.

A renamed option still works under its old name, with a warning. A removed one is passed over, with a warning. An entry
goes at the next major release but one, and from then on the name is an error like any unknown name.
"""

RENAMED = {
    # old name: (new name, release)
    "cache.dir": ("cache.path", "2.4"),
    "log.file": ("log.path", "3.0"),
    "cache.clean_every": ("cache.sweep_interval", "3.3"),
    "access.networks": ("access.allow", "3.5"),
}

REMOVED = {
    # name: release
    "server.daemon": "3.0",
    "server.threads_per_worker": "3.2",
    "access.upload_token": "3.4",
}


def translate(name):
    """(the name of today or None, the warning or None) for a name in a config file."""
    if name in RENAMED:
        new, release = RENAMED[name]
        return new, f"{name} is called {new} since {release}"
    if name in REMOVED:
        return None, f"{name} does nothing since {REMOVED[name]}"
    return name, None
