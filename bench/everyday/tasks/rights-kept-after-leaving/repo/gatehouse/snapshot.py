"""Reads and writes a directory as three files: people.json, groups.json and folders.json."""
import json
from pathlib import Path
from typing import Union

from gatehouse.directory import Directory

PARTS = ("people", "groups", "folders")


def load(folder: Union[str, Path]) -> Directory:
    folder = Path(folder)
    return Directory.from_dict({part: json.loads((folder / f"{part}.json").read_text(encoding="utf-8"))
                                for part in PARTS})


def save(directory: Directory, folder: Union[str, Path]) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    data = directory.to_dict()
    for part in PARTS:
        text = json.dumps(data[part], indent=1, ensure_ascii=False, sort_keys=True)
        (folder / f"{part}.json").write_text(text + "\n", encoding="utf-8")
