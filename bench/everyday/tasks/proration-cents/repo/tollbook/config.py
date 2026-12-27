"""Where the data lives. TOLLBOOK_DATA points a test or a dry run at another folder."""
import os
from pathlib import Path

DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data"


def data_folder() -> Path:
    return Path(os.environ.get("TOLLBOOK_DATA") or DEFAULT_DATA)


def accounts_folder() -> Path:
    return data_folder() / "accounts"
