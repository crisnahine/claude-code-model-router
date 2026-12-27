"""Reads what the receiver writes for each pass of a satellite. docs/readings.md has the format."""
from pathlib import Path
from typing import NamedTuple

from swellbook import tenths, times
from swellbook.errors import SwellbookError


class Pass(NamedTuple):
    clocks: list  # (buoy, setting, seconds ahead)
    readings: list  # (buoy, setting, clock, wave, gust, pressure), in the order in which they were received


def read(path):
    try:
        lines = Path(path).read_text().splitlines()
    except OSError as error:
        raise SwellbookError(f"{path}: {error.strerror}") from None
    clocks, readings = [], []
    for number, line in enumerate(lines, 1):
        words = line.split()
        if not words or words[0].startswith("#") or words[0] == "received":
            continue
        try:
            if words[0] == "clock":
                _, buoy, setting, ahead = words
                clocks.append((buoy, int(setting), int(ahead)))
            else:
                buoy, setting, clock, wave, gust, pressure = words
                readings.append((buoy, int(setting), times.parse(clock), *map(tenths.parse, (wave, gust, pressure))))
        except ValueError:
            raise SwellbookError(f"{path}, line {number}: can't read {line!r}") from None
        except SwellbookError as error:
            raise SwellbookError(f"{path}, line {number}: {error}") from None
    return Pass(clocks, readings)
