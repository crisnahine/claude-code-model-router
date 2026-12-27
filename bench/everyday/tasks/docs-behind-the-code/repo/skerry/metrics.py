"""Counters, and the page on which a monitoring system reads them."""
import threading

HELP = {
    "requests": "Requests by outcome",
    "bytes_served": "Bytes sent to clients",
    "upstream_tries": "Tries at an upstream, further ones included",
    "swept": "Objects that a sweep dropped",
    "refused": "Requests refused, by reason",
}


class Counters:
    def __init__(self):
        self.lock = threading.Lock()
        self.values = {}

    def add(self, name, amount=1, **labels):
        if name not in HELP:
            raise KeyError(f"no counter is called {name}")
        key = (name, tuple(sorted(labels.items())))
        with self.lock:
            self.values[key] = self.values.get(key, 0) + amount

    def page(self):
        """The counters as text, in a fixed order."""
        with self.lock:
            values = dict(self.values)
        lines = []
        for name in sorted(HELP):
            rows = sorted((labels, value) for (counter, labels), value in values.items() if counter == name)
            if not rows:
                continue
            lines.append(f"# HELP skerry_{name}_total {HELP[name]}")
            lines.append(f"# TYPE skerry_{name}_total counter")
            for labels, value in rows:
                inner = ",".join(f'{key}="{text}"' for key, text in labels)
                lines.append(f"skerry_{name}_total{{{inner}}} {value}" if inner else f"skerry_{name}_total {value}")
        return "\n".join(lines) + "\n" if lines else ""
