import configparser
import os
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "settings"


def load(env=None):
    """default.ini, and over it the file of the place where this runs."""
    parser = configparser.ConfigParser()
    names = ["default", env or os.environ.get("REGDESK_ENV", "staging")]
    parser.read([FOLDER / f"{name}.ini" for name in names], encoding="utf-8")
    return parser
