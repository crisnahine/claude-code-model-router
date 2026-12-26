"""Reads one layer: a file, with everything that it includes."""
import os
from pathlib import Path

from moorings.conf.errors import ConfigError, FileProblem
from moorings.conf.settings import Setting
from moorings.conf.syntax import Include, parse


class LayerReader:
    def __init__(self, root):
        self._root = Path(root)

    def read(self, path):
        """The settings of the layer that starts with this file: a dict of full names."""
        table = {}
        self._read(path, path.parent, table, ())
        return table

    def _read(self, path, folder, table, within):
        """`within` holds the files that are being read around this one, the outermost first."""
        real = path.resolve()
        if real in within:
            raise ConfigError(f"{self._shown(path)} includes itself, by way of {len(within)} files")
        for statement in parse(self._text(path), self._shown(path)):
            if isinstance(statement, Include):
                other = folder / statement.path
                if other.exists() or not statement.optional:
                    self._read(other, folder, table, (*within, real))
            else:
                self._put(table, statement, f"{self._shown(path)}:{statement.line}")

    def _put(self, table, assignment, origin):
        text = assignment.text
        before = table.get(assignment.name)
        if assignment.adds and before is not None:
            if not text:
                return
            if before.text:
                text = f"{before.text}\n{text}"
        table[assignment.name] = Setting(text, origin)

    def _text(self, path):
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise FileProblem(f"can't read {self._shown(path)}: {error}") from error

    def _shown(self, path):
        """The path as seen from the root, with slashes on every system."""
        try:
            return Path(os.path.relpath(path, self._root)).as_posix()
        except ValueError:  # another drive
            return str(path)
