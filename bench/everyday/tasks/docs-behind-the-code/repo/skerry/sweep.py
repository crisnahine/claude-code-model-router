"""Keep the store within its size: what was used longest ago goes first."""
import threading


def victims(entries, max_size, low_water):
    """The keys to drop. Nothing goes until the store is over max_size, and then as much as brings it down to
    low_water percent of it, so that the next sweep has nothing to do for a while."""
    total = sum(entry.size for entry in entries)
    if total <= max_size:
        return []
    goal = max_size * low_water // 100
    keys = []
    for entry in sorted(entries, key=lambda entry: (entry.used, entry.key)):
        if total <= goal:
            break
        keys.append(entry.key)
        total -= entry.size
    return keys


def sweep(store):
    """One pass over the store. Returns how many objects it dropped."""
    settings = store.settings
    keys = victims(list(store.entries.values()), settings["cache.max_size"], settings["cache.low_water"])
    for key in keys:
        store.drop(key)
    return len(keys)


class Sweeper(threading.Thread):
    """Sweeps until it is stopped. The interval is read each time, so a reload changes it."""

    def __init__(self, store, count=lambda dropped: None):
        super().__init__(name="skerry-sweep", daemon=True)
        self.store, self.count = store, count
        self.stopped = threading.Event()

    def run(self):
        while not self.stopped.wait(self.store.settings["cache.sweep_interval"] / 1000):
            self.count(sweep(self.store))

    def stop(self):
        self.stopped.set()
