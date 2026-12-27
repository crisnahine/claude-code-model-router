"""The dishes. Each one is read by a thread of its own."""
import threading


class Dish(threading.Thread):
    def __init__(self, name, lines, station):
        super().__init__(name=name, daemon=True)
        self._lines, self._station = lines, station

    def run(self):
        for line in self._lines:
            if line.strip():
                self._station.hear(line)


def listen(sources, station):
    """Read all sources at the same time, and return when they have ended. `sources` has the lines for each name."""
    dishes = [Dish(name, lines, station) for name, lines in sources.items()]
    for dish in dishes:
        dish.start()
    for dish in dishes:
        dish.join()
