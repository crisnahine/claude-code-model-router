"""Reads a branch's file: encoding, separator, header and rows (docs/import-rules.md, sections 1 and 2)."""
import csv
import io
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from tradebook import tables

SEPARATORS = (";", ",", "\t")
CLEAR = "<clear>"


def clean(cell):
    """The cell without white space at its ends and with single spaces inside."""
    return " ".join(cell.split())


def is_empty(cleaned):
    return cleaned in ("", "-") or cleaned.lower() == "n/a"


def is_clear(cleaned):
    return cleaned.lower() == CLEAR


@dataclass
class Row:
    line: int
    cells: Dict[str, str]  # field -> cleaned cell, for the columns that the file has
    too_long: bool = False


@dataclass
class Sheet:
    separator: str = ""
    header_line: int = 0
    rows: List[Row] = field(default_factory=list)
    problems: List[tuple] = field(default_factory=list)  # (line, field, code, value)
    refused: bool = False


def _decode(data) -> Optional[str]:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            pass
    return None


def _lines(text, separator):
    """(line on which it begins, cleaned cells) of each row that isn't skipped."""
    found, begins = [], 1
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=separator)
    for cells in reader:
        cells = [clean(cell) for cell in cells]
        if not all(is_empty(cell) for cell in cells):
            found.append((begins, cells))
        begins = reader.line_num + 1
    return found


def _same(heading):
    return "".join(letter for letter in heading.lower() if letter.isalnum())


def _header(sheet, headings):
    """The field of each column, or None for a column that is ignored."""
    known = {_same(heading): name for heading, name in tables.headings()}
    columns = []
    for heading in headings:
        name = None if is_empty(heading) else known.get(_same(heading))
        if name in columns and name:
            sheet.problems.append((sheet.header_line, name, "duplicate_column", heading))
            sheet.refused = True
            name = None
        elif name is None and not is_empty(heading):
            sheet.problems.append((sheet.header_line, "", "unknown_column", heading))
        columns.append(name)
    if "ref" not in columns:
        sheet.problems.append((sheet.header_line, "ref", "missing_column", ""))
        sheet.refused = True
    return columns


def read(data):
    """The Sheet of a file's bytes. A sheet that is refused has no rows."""
    text = _decode(data)
    if text is None:
        return Sheet(problems=[(0, "", "encoding", "")], refused=True)
    lines = {separator: _lines(text, separator) for separator in SEPARATORS}
    separator = max(SEPARATORS, key=lambda each: len(lines[each][0][1]) if lines[each] else 0)
    if not lines[separator]:
        return Sheet(problems=[(0, "", "no_header", "")], refused=True)
    (header_line, headings), *rest = lines[separator]
    sheet = Sheet(separator, header_line)
    columns = _header(sheet, headings)
    if sheet.refused:
        return sheet
    for line, cells in rest:
        too_long = not all(is_empty(cell) for cell in cells[len(columns):])
        cells += [""] * (len(columns) - len(cells))
        sheet.rows.append(Row(line, {name: cell for name, cell in zip(columns, cells) if name}, too_long))
    return sheet
