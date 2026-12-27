"""What stands between the dishes and the weather service: a lane for each buoy, and some threads that handle what is in them.
docs/lanes.md says what the lanes promise."""
import heapq
import threading
import time
from collections import deque

from tideway.errors import Closed, Full


class _Message:
    def __init__(self, number, buoy, content, tries):
        self.number, self.buoy, self.content, self.tries = number, buoy, content, tries


class _Caller:
    """Somebody who waits for something of the lanes. `answer` is there when the waiting is over."""

    def __init__(self, lock, **about):
        self._told, self.answer = threading.Condition(lock), None
        self.__dict__.update(about)

    def tell(self, answer):
        self.answer = answer
        self._told.notify()

    def wait(self, timeout):
        """Returns the answer, or None when there is none in time. The lock has to be held."""
        self._told.wait_for(lambda: self.answer is not None, timeout)
        return self.answer


class Lanes:
    def __init__(self, handle, workers=4, room=100, pause=30, tries=3):
        self._handle = handle
        self._room, self._pause, self._tries = room, pause, tries
        # Everything below is only touched with this lock. `handle` is never called with it.
        self._lock = threading.Lock()
        self._news = threading.Condition(self._lock)  # for the workers
        self._number = 0
        self._lanes = {}  # buoy -> the messages of it that wait
        self._waiting = 0  # messages in all lanes together
        self._line = deque()  # the buoys that a worker may take a message of
        self._away = set()  # the buoys that have a message in `handle`, or on its pause
        self._pauses = []  # (when it's over, number of the message, buoy)
        self._handled = {}  # number -> message
        self._callers = deque()  # those that wait for room
        self._flushes = []
        self._closed = self._dropping = False
        self._dropped = []
        self.failed = []
        self._workers = [threading.Thread(target=self._work, name=f"lanes {n + 1}", daemon=True) for n in range(workers)]
        for worker in self._workers:
            worker.start()

    @property
    def waiting(self):
        with self._lock:
            return self._waiting

    def put(self, buoy, message, timeout=None):
        with self._lock:
            if self._called_by_handle():
                self._take(buoy, message)
                return
            if self._closed:
                raise Closed(f"the lanes are closed, the message for {buoy} isn't taken")
            if not self._callers and self._waiting < self._room:
                self._take(buoy, message)
                return
            caller = _Caller(self._lock, buoy=buoy, message=message)
            self._callers.append(caller)
            answer = caller.wait(timeout)
            if answer is None:
                self._callers.remove(caller)
                raise Full(f"no room for a message of {buoy} in {timeout} s")
            if answer == "closed":
                raise Closed(f"the lanes were closed while a message of {buoy} was waiting for room")

    def flush(self, timeout=None):
        with self._lock:
            self._not_in_handle("flush")
            numbers = set(self._handled).union(message.number for lane in self._lanes.values() for message in lane)
            if not numbers:
                return True
            caller = _Caller(self._lock, numbers=numbers)
            self._flushes.append(caller)
            answer = caller.wait(timeout)
            if answer is None:
                self._flushes.remove(caller)
            return answer == "done"

    def close(self, drop=False):
        with self._lock:
            self._not_in_handle("close")
            self._closed = True
            while self._callers:
                self._callers.popleft().tell("closed")
            if drop:
                self._drop()
            self._end_pauses(everybody=True)
            self._news.notify_all()
        for worker in self._workers:
            worker.join()
        if not drop:
            return []
        with self._lock:
            dropped, self._dropped = sorted(self._dropped, key=lambda message: message.number), []
        return [(message.buoy, message.content) for message in dropped]

    # What follows is called with the lock.

    def _called_by_handle(self):
        return threading.current_thread() in self._workers

    def _not_in_handle(self, what):
        if self._called_by_handle():
            raise RuntimeError(f"handle can't call {what}, which would wait for itself")

    def _take(self, buoy, content):
        self._number += 1
        message = _Message(self._number, buoy, content, self._tries)
        if self._dropping:
            self._dropped.append(message)
            return
        self._lanes.setdefault(buoy, deque()).append(message)
        self._waiting += 1
        if buoy not in self._away and len(self._lanes[buoy]) == 1:
            self._line_up(buoy)

    def _line_up(self, buoy):
        self._end_pauses()  # they came first
        self._line.append(buoy)
        self._news.notify_all()

    def _end_pauses(self, everybody=False):
        while self._pauses and (everybody or self._pauses[0][0] <= time.monotonic()):
            _, _, buoy = heapq.heappop(self._pauses)
            self._away.discard(buoy)
            self._line.append(buoy)

    def _give_room(self):
        while self._callers and self._waiting < self._room:
            caller = self._callers.popleft()
            self._take(caller.buoy, caller.message)
            caller.tell("taken")

    def _drop(self):
        self._dropping = True
        for lane in self._lanes.values():
            for message in lane:
                self._dropped.append(message)
                self._gone(message, "dropped")
        self._lanes, self._waiting, self._pauses = {}, 0, []
        self._line.clear()

    def _gone(self, message, how):
        for caller in list(self._flushes):
            if message.number not in caller.numbers:
                continue
            caller.numbers.remove(message.number)
            if how == "dropped" or not caller.numbers:
                self._flushes.remove(caller)
                caller.tell(how)

    # The workers.

    def _work(self):
        while True:
            message = self._next()
            if message is None:
                return
            try:
                self._handle(message.buoy, message.content)
            except Exception as error:
                self._ended(message, error)
            else:
                self._ended(message)

    def _next(self):
        """The message whose turn it is, or None when there won't be one any more."""
        with self._lock:
            while True:
                self._end_pauses()
                if self._line:
                    buoy = self._line.popleft()
                    message = self._lanes[buoy].popleft()
                    self._waiting -= 1
                    self._away.add(buoy)
                    self._handled[message.number] = message
                    self._give_room()
                    return message
                if self._closed and not self._handled:
                    return None
                self._news.wait(self._pauses[0][0] - time.monotonic() if self._pauses else None)

    def _ended(self, message, error=None):
        with self._lock:
            del self._handled[message.number]
            message.tries -= 1
            if error is None or not message.tries:
                if error is not None:
                    self.failed.append((message.buoy, message.content, error))
                self._gone(message, "done")
            elif self._dropping:
                self._dropped.append(message)
                self._gone(message, "dropped")
            else:
                self._lanes.setdefault(message.buoy, deque()).appendleft(message)
                self._waiting += 1
                if not self._closed:
                    heapq.heappush(self._pauses, (time.monotonic() + self._pause, message.number, message.buoy))
                    self._news.notify_all()
                    return
            self._away.discard(message.buoy)
            if self._lanes.get(message.buoy):
                self._line_up(message.buoy)
            else:
                self._lanes.pop(message.buoy, None)
            if self._closed:
                self._news.notify_all()
