"""The tables of data/ (docs/data-files.md), read once."""
import csv
import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def _csv(name):
    with open(DATA / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file, delimiter=";"))


@lru_cache(maxsize=None)
def countries():
    """code -> country, as in countries.json."""
    with open(DATA / "countries.json", encoding="utf-8") as file:
        return {country["code"]: country for country in json.load(file)}


@lru_cache(maxsize=None)
def branches():
    """code -> {"code", "number", "name", "open"}."""
    return {row["code"]: {"code": row["code"], "number": int(row["number"]), "name": row["name"],
                          "open": row["status"] == "open"} for row in _csv("branches.csv")}


@lru_cache(maxsize=None)
def headings():
    """(heading, field) pairs of column-names.csv, as they are written there."""
    return tuple((row["heading"], row["field"]) for row in _csv("column-names.csv"))


@lru_cache(maxsize=None)
def problem_texts():
    """code -> {"code", "severity", "text"}."""
    return {row["code"]: row for row in _csv("problem-texts.csv")}
