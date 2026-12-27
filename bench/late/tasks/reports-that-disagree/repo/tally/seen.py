"""Which events were taken before."""
from collections import OrderedDict

KEEP = 5000


class Seen:
    def __init__(self, ids=()):
        self._ids = OrderedDict.fromkeys(ids)

    def first_time(self, event_id):
        """Whether this id is new. Remembers it."""
        if event_id in self._ids:
            self._ids.move_to_end(event_id)
            return False
        self._ids[event_id] = None
        if len(self._ids) > KEEP:  # tills send again within minutes
            self._ids.popitem(last=False)
        return True

    def dump(self):
        return list(self._ids)
