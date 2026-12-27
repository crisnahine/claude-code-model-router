"""The room on a train, and which goods can share one."""
import json
from pathlib import Path

PAIRS = json.loads((Path(__file__).resolve().parent.parent / "data" / "dangerous.json").read_text(encoding="utf-8"))


def units(box):
    """One for each ten feet begun."""
    return -(-box["feet"] // 10)


def aboard(state, train):
    """The boxes that are booked on a train, by number."""
    return {number: box for number, box in sorted(state["boxes"].items()) if box["train"] == train}


def left(state, number):
    """(units, kilos, sockets) that are still free on a train"""
    train, boxes = state["trains"][number], aboard(state, number).values()
    return (train["units"] - sum(units(box) for box in boxes),
            train["kilos"] - sum(box["kilos"] for box in boxes),
            train["sockets"] - sum(box["cooled"] for box in boxes))


def clash(one, other):
    """Whether two boxes can't be on the same train."""
    return [one["dangerous"], other["dangerous"]] in PAIRS or [other["dangerous"], one["dangerous"]] in PAIRS
