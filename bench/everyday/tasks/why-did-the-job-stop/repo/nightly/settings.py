"""The settings of a run: config/default.ini, the file of the environment on top, then the section of the area."""
import configparser
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent


class Settings(NamedTuple):
    batch_size: int
    attempts: int
    inbox: Path
    archive: Path
    after_days: int
    keep_days: int
    database: Path
    cycles: Path


def load(env, area=None, root=ROOT):
    folder = Path(root) / "config"
    ini = configparser.ConfigParser()
    with open(folder / "default.ini", encoding="utf-8") as fh:
        ini.read_file(fh)
    if env != "default":
        with open(folder / f"{env}.ini", encoding="utf-8") as fh:
            ini.read_file(fh)
    values = dict(ini["import"])
    if area and ini.has_section(f"import.{area}"):
        values.update(ini[f"import.{area}"])
    return Settings(
        batch_size=int(values["batch_size"]),
        attempts=int(values["attempts"]),
        inbox=Path(root) / values["inbox"],
        archive=Path(root) / values["archive"],
        after_days=ini.getint("estimate", "after_days"),
        keep_days=ini.getint("purge", "keep_days"),
        database=Path(root) / ini.get("database", "path"),
        cycles=folder / "cycles.csv",
    )
