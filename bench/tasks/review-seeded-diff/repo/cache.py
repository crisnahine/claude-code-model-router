"""A small cache for figures that are costly to work out. An entry stays until it is dropped."""


class Cache:
    def __init__(self):
        self._items = {}

    def get(self, key):
        return self._items.get(key)

    def put(self, key, value):
        self._items[key] = value

    def drop(self, key):
        self._items.pop(key, None)
