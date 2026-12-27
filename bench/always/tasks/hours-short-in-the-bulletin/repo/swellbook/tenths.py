"""Waves, gusts and pressures have one decimal. They are kept as whole tenths, so that sums are exact."""
import re

from swellbook.errors import SwellbookError


def parse(text):
    if not re.fullmatch(r"\d+\.\d", text):
        raise SwellbookError(f"{text} is no value with one decimal")
    return int(text.replace(".", ""))


def show(value):
    return f"{value // 10}.{value % 10}"


def mean(values):
    """The mean, halves rounded up."""
    return (2 * sum(values) + len(values)) // (2 * len(values))
