"""What the handlers of all kinds need from the body of an upload."""
from meterhouse.errors import Refused

LIMIT_MB = 2
TABLES = ("text/csv", "text/plain", "application/vnd.ms-excel")


def media_type(request, allowed):
    """The type of the file, if we take it and the file isn't too large."""
    kind = request.header("Content-Type").partition(";")[0].strip().lower()
    if kind not in allowed:
        raise Refused("wrong_type", type=kind or "unknown", allowed=", ".join(allowed))
    if len(request.body) > LIMIT_MB * 1024 * 1024:
        raise Refused("too_large", limit=LIMIT_MB)
    return kind


def text_of(request):
    """The text of a table, without the byte order mark that spreadsheets put before it."""
    media_type(request, TABLES)
    try:
        return request.body.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refused("not_utf8") from None


def header_and_rows(lines):
    """The first of the lines that aren't blank, and those below it. A table without a row is empty."""
    if len(lines) < 2:
        raise Refused("empty_file")
    return lines[0], lines[1:]


def named(header, wanted):
    """The header line in small letters, if every column that we want is in it."""
    names = [cell.lower() for cell in header]
    missing = [name for name in wanted if name not in names]
    if missing:
        raise Refused("wrong_header", missing=", ".join(missing))
    return names
