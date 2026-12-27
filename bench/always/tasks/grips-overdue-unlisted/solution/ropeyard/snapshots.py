"""Where everything stood at the end of a month, so that not every answer has to begin at the first entry."""
import json
from pathlib import Path

from ropeyard.state import State
from ropeyard.times import end_of

# 3: up to 2, a snapshot could lack what was entered or voided after an earlier month had been closed.
FORMAT = 3


class Snapshots:
    def __init__(self, folder):
        self.folder = Path(folder)

    def newest(self, until, holds):
        """The last month that was over at a moment and has a snapshot, with the state at its end; (None, a new state) if none has.
        `holds` is asked with the month and the number of the last entry that a snapshot could know, and says whether the journal
        still says the same about that time."""
        for path in sorted(self.folder.glob("*.json"), reverse=True):
            if end_of(path.stem) <= until:
                data = json.loads(path.read_text(encoding="utf-8"))
                if data["format"] == FORMAT and holds(data["month"], data["seq"]):
                    return data["month"], State(data["parts"], data["lifts"])
        return None, State()

    def write(self, month, seq, state):
        self.folder.mkdir(parents=True, exist_ok=True)
        data = {"format": FORMAT, "month": month, "seq": seq, "parts": state.parts, "lifts": state.lifts}
        text = json.dumps(data, indent=1, sort_keys=True)
        (self.folder / f"{month}.json").write_text(text + "\n", encoding="utf-8")
