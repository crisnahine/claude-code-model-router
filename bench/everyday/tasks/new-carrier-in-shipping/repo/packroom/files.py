"""Where the files beside the code are."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read_json(name):
    with open(ROOT / name, encoding="utf-8") as f:
        return json.load(f)


def read_rows(name):
    """The rows of a CSV file as dicts, by the names in its first line."""
    with open(ROOT / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))
