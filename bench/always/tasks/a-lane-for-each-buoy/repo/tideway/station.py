"""The station: takes what the dishes hear, and has it handed to the weather service."""
import json
import threading
from pathlib import Path

from tideway import messages
from tideway.errors import MessageError
from tideway.lanes import Lanes


class Station:
    def __init__(self, service, folder=".", **lanes):
        self._service = service
        self._folder = Path(folder)
        self._lock = threading.Lock()
        self.heard = self.unreadable = 0
        self.lanes = Lanes(self._hand_on, **lanes)

    def hear(self, line):
        """Called by the threads of the dishes, for each line."""
        try:
            message = messages.parse(line)
        except MessageError:
            with self._lock:
                self.unreadable += 1
            return
        with self._lock:
            self.heard += 1
        self.lanes.put(message.buoy, message)

    def _hand_on(self, buoy, message):
        self._service.send(message.body())
        if isinstance(message, messages.Message) and message.lost:
            self.lanes.put(buoy, messages.Request(buoy, message.lost))

    def stop(self, hurry=False):
        """End the work. In a hurry, what waits is written to left.jsonl for the next start."""
        left = self.lanes.close(drop=hurry)
        if left:
            with (self._folder / "left.jsonl").open("a") as file:
                for _, message in left:
                    file.write(json.dumps(message.body()) + "\n")
        return len(left)

    def report(self):
        with self._lock:
            return {"heard": self.heard, "unreadable": self.unreadable, "waiting": self.lanes.waiting, "failed": len(self.lanes.failed)}
