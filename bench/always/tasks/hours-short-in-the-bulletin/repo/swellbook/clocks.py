"""How far the clock of each buoy is ahead of UTC, for each setting of it."""
import json
from pathlib import Path

from swellbook.errors import SwellbookError
from swellbook.files import replace
from swellbook.readings import Reading


class Clocks:
    def __init__(self, path):
        self._path = Path(path)
        self._ahead = json.loads(self._path.read_text()) if self._path.exists() else {}

    def learn(self, buoy, setting, ahead):
        settings = self._ahead.setdefault(buoy, {})
        if settings.setdefault(str(setting), ahead) != ahead:
            raise SwellbookError(f"setting {setting} of {buoy} is {settings[str(setting)]} s ahead already, not {ahead} s")

    def knows(self, buoy, setting):
        return str(setting) in self._ahead.get(buoy, {})

    def corrected(self, sent):
        """The reading with the time in UTC at which it was made."""
        ahead = self._ahead[sent.buoy][str(sent.setting)]
        return Reading(sent.n, sent.buoy, sent.clock - ahead, sent.wave, sent.gust, sent.pressure)

    def save(self):
        replace(self._path, json.dumps(self._ahead, indent=1, sort_keys=True) + "\n")
