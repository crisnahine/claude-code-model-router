"""What stands between the dishes and the weather service. docs/lanes.md says what it's going to be. This is a stopgap that
handles each message in the thread that puts it, one at a time."""
import threading
import time

from tideway.errors import Closed


class Lanes:
    def __init__(self, handle, workers=4, room=100, pause=30, tries=3):
        self._handle = handle
        self._pause, self._tries = pause, tries
        self._lock = threading.RLock()  # `handle` may put, too
        self._closed = False
        self.failed = []

    @property
    def waiting(self):
        return 0

    def put(self, buoy, message, timeout=None):
        with self._lock:
            if self._closed:
                raise Closed(f"no message is taken any more, {buoy} has to wait for the next pass")
            for left in reversed(range(self._tries)):
                try:
                    self._handle(buoy, message)
                    return
                except Exception as error:
                    if not left:
                        self.failed.append((buoy, message, error))
                    else:
                        time.sleep(self._pause)

    def flush(self, timeout=None):
        with self._lock:
            return True

    def close(self, drop=False):
        with self._lock:
            self._closed = True
            return []
