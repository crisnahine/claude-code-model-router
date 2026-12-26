"""Tables and amounts for people."""


def money(cents: int) -> str:
    """1234567 as 12,345.67, with a minus in front where it's below zero."""
    sign, cents = ("-", -cents) if cents < 0 else ("", cents)
    return f"{sign}{cents // 100:,}.{cents % 100:02d}"


def table(head, rows, right=()) -> str:
    """Columns as wide as their widest cell. `right` has the numbers of the columns to align on the right."""
    widths = [max(len(row[n]) for row in [head, *rows]) for n in range(len(head))]
    lines = []
    for row in [head, ["-" * w for w in widths], *rows]:
        cells = [cell.rjust(widths[n]) if n in right else cell.ljust(widths[n]) for n, cell in enumerate(row)]
        lines.append("  ".join(cells).rstrip())
    return "\n".join(lines)
