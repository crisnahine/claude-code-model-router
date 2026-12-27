"""Reads and writes the files in data/. docs/data-files.md describes them."""
import datetime
import json

from quotabook.book import QuotaBook


def quotas(folder, year):
    kept = json.loads((folder / f"quotas-{year}.json").read_text(encoding="utf-8"))
    return {(vessel, stock): kg for vessel, stocks in kept.items() for stock, kg in stocks.items()}


def load(folder, year):
    """The book with all that is in the log."""
    book = QuotaBook(year, quotas(folder, year))
    path = folder / f"log-{year}.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else ():
        step = json.loads(line)
        day = datetime.date.fromisoformat(step["day"])
        if step["do"] == "land":
            book.land(day, step["vessel"], step["stock"], step["kg"], step["form"])
        elif step["do"] == "swap":
            book.swap(day, step["giver"], step["taker"], step["stock"], step["kg"])
        elif step["do"] == "close":
            book.close(step["stock"], day)
        else:
            raise ValueError(f"the log has the unknown step {step['do']}")
    return book


def add(folder, year, **step):
    with open(folder / f"log-{year}.jsonl", "a", encoding="utf-8") as file:
        file.write(json.dumps(step) + "\n")
