"""Where the answer sheets go. docs/archive.md says what an archive does."""
import asyncio
import json
import os
from pathlib import Path


class ArchiveBusy(Exception):
    """The archive didn't take the sheet, and what it had before is still there. It may be asked again later."""


class FolderArchive:
    """A folder on the file server, with one file for each candidate."""

    def __init__(self, folder):
        self.folder = Path(folder)

    async def save(self, candidate, sheet):
        try:
            await asyncio.get_running_loop().run_in_executor(None, self._write, candidate, sheet)
        except OSError as error:
            raise ArchiveBusy(str(error)) from error

    def _write(self, candidate, sheet):
        path = self._path(candidate)
        part = path.with_suffix(".part")
        with open(part, "w", encoding="utf-8") as file:
            json.dump({"candidate": candidate, "answers": sheet}, file, ensure_ascii=False, indent=1, sort_keys=True)
            file.flush()
            os.fsync(file.fileno())
        os.replace(part, path)

    def load(self, candidate):
        """The answers that the archive has, or None."""
        try:
            return json.loads(self._path(candidate).read_text(encoding="utf-8"))["answers"]
        except FileNotFoundError:
            return None

    def candidates(self):
        return sorted(path.stem for path in self.folder.glob("*.json"))

    def _path(self, candidate):
        return self.folder / f"{candidate}.json"
