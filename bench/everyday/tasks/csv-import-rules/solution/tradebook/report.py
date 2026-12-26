"""The problems of an import as a file for a spreadsheet (docs/error-report.md)."""
import csv

from tradebook import tables

COLUMNS = ("line", "ref", "column", "severity", "code", "value", "message")


def harmless(value):
    """A cell that begins like a formula would be run as one."""
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def write(problems, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";", lineterminator="\r\n")
        writer.writerow(COLUMNS)
        for problem in problems:
            writer.writerow([problem["line"], problem["ref"], problem["column"], problem["severity"], problem["code"],
                             harmless(problem["value"]), tables.problem_texts()[problem["code"]]["text"]])
