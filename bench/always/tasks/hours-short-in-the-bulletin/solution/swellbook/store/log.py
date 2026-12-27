"""The readings that aren't in a segment yet, in log.txt, just as the buoys sent them."""
from swellbook.readings import Sent


class Log:
    def __init__(self, path):
        self._path = path
        self._held = {}
        if path.exists():
            for line in path.read_text().splitlines():
                n, buoy, *rest = line.split()
                self._hold(Sent(int(n), buoy, *map(int, rest)))

    def _hold(self, sent):
        self._held[sent.buoy, sent.clock, sent.setting] = sent  # sent again: the later one counts

    def append(self, readings):
        with self._path.open("a") as file:
            for sent in readings:
                self._hold(sent)
                file.write(" ".join(map(str, sent)) + "\n")

    def __len__(self):
        return len(self._held)

    def __iter__(self):
        """The readings, by buoy and what its clock showed. That isn't the order of their times in UTC."""
        for key in sorted(self._held):
            yield self._held[key]

    def clear(self):
        self._held = {}
        self._path.write_text("")
