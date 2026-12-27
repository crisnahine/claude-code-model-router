"""The register of the rooms."""
import csv


def read(path):
    """The rows of the register, in its order."""
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def watched(register):
    """The rows of the rooms that Coldwatch looks at."""
    return [row for row in register if row["state"] == "in use"]
