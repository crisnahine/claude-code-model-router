"""Queues between the services. A message is a JSON file, and its name begins with the time, so the oldest comes first."""
import json
import os
import time
import uuid
from pathlib import Path


class Queue:
    def __init__(self, settings, name: str):
        self.folder = Path(settings.get("store.queues")) / name
        self.folder.mkdir(parents=True, exist_ok=True)

    def put(self, **message) -> None:
        name = f"{time.time_ns():020d}-{uuid.uuid4().hex[:8]}"
        partial = self.folder / f"{name}.part"
        partial.write_text(json.dumps(message), encoding="utf-8")
        os.replace(partial, self.folder / f"{name}.json")

    def take(self):
        """The oldest message and a function that confirms it, or None. A message that isn't confirmed within ten minutes
        comes back."""
        self._bring_back(older_than=600)
        for path in sorted(self.folder.glob("*.json")):
            mine = path.with_suffix(".taken")
            try:
                os.rename(path, mine)
            except FileNotFoundError:
                continue  # another worker was faster
            os.utime(mine)
            return json.loads(mine.read_text(encoding="utf-8")), mine.unlink
        return None

    def __len__(self) -> int:
        return len(list(self.folder.glob("*.json")))

    def _bring_back(self, older_than: float) -> None:
        for path in self.folder.glob("*.taken"):
            try:
                if time.time() - path.stat().st_mtime > older_than:
                    os.rename(path, path.with_suffix(".json"))
            except FileNotFoundError:
                pass


def work(queue: Queue, handle, pause: float = 1.0) -> None:
    """Hand each message to `handle`, for ever. One that raises stays in the queue and comes back later."""
    while True:
        taken = queue.take()
        if taken is None:
            time.sleep(pause)
            continue
        message, confirm = taken
        try:
            handle(message)
        except Exception as exc:  # a worker must outlive a bad photo
            print(f"{queue.folder.name}: {message} failed: {exc!r}", flush=True)
        else:
            confirm()
