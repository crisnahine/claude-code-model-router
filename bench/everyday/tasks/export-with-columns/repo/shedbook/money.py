"""Money is a whole number of pence in the code, and pounds with two decimals in the books and in what we print."""
import re

from shedbook.errors import DataError


def parse(text):
    if not text:
        return 0
    match = re.fullmatch(r"(\d+)(?:\.(\d\d))?", text)
    if not match:
        raise DataError(f"{text!r} is no amount, expected one such as 12.50")
    return int(match.group(1)) * 100 + int(match.group(2) or 0)


def show(pence):
    return f"{pence // 100}.{pence % 100:02d}"
