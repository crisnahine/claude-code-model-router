"""Amounts are whole numbers of cents. This is how people see them."""


def text(cents):
    """€ 1,250.00"""
    return f"€ {cents // 100:,}.{cents % 100:02d}"


def plain(cents):
    """1250.00, for files that other programs read."""
    return f"{cents // 100}.{cents % 100:02d}"
