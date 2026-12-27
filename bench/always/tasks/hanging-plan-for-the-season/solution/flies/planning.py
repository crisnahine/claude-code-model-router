"""The hanging plan of a season: what hangs on which bar (docs/hanging-rules.md)."""
import datetime
import json
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple, Optional, Tuple

from flies import house, shows
from flies.errors import DataError
from flies.units import grams

BLOCKS = (12, 6, 2)
LAMPS_ON_A_STRIP = 6
GAP, GAP_WHEN_MOVING = 5, 15


class Stay(NamedTuple):
    show: str
    first: str
    last: str

    def meets(self, first, last):
        """Whether it shares a day with these."""
        return self.first <= last and first <= self.last


class Load(NamedTuple):
    stay: Stay
    pieces: Tuple[str, ...]
    at: int
    give: int
    depth: int
    moves: bool
    weight: int


class Hung(NamedTuple):
    load: Load
    bar: house.Bar


# What a piece weighs


def _weight(piece, stock, fabrics):
    """In grams, rounded up (section 1)."""
    made = piece.made_of
    if piece.kind == "lamps":
        lamps = sum(count * (stock[name].weight + sum(stock[need].weight for need in stock[name].needs))
                    for name, count in made["lamps"].items())
        return lamps + -(-sum(made["lamps"].values()) // LAMPS_ON_A_STRIP) * stock["strip"].weight
    if piece.kind == "cloth":
        width = Fraction(made["width_cm"], 100)
        weight = width * (100 + made.get("fullness", 0)) / 100 * Fraction(made["height_cm"], 100) * fabrics[made["fabric"]]
        if made.get("hem"):
            weight += width * stock[made["hem"]].weight
    else:
        weight = Fraction(grams(made["weight_kg"]))
    weight = weight * 105 / 100
    return -(-weight.numerator // weight.denominator)


def _loads(folder, stay, stock, fabrics):
    pieces = shows.load(folder, stay.show).pieces
    for host in pieces:
        if host.on:
            continue
        group = [host] + [piece for piece in pieces if piece.on == host.id]
        yield Load(stay, tuple(piece.id for piece in group), host.at, host.give, max(piece.depth for piece in group),
                   any(piece.moves for piece in group), sum(_weight(piece, stock, fabrics) for piece in group))


# Where it hangs


def _blocks(load, bar) -> Optional[dict]:
    """How many of which blocks balance the load (section 3)."""
    if bar.drive == "motor":
        return None
    left = (load.weight + (1000 if load.moves else 0)) // 2000 * 2
    counts = {}
    for size in BLOCKS:
        counts[str(size)], left = divmod(left, size)
    return counts


def _carries(bar, load):
    blocks = _blocks(load, bar)
    return load.weight <= bar.limit and (blocks is None or sum(blocks.values()) <= bar.cradle)


def _wide_enough(position, load, other_position, other_depth, other_moves):
    gap = GAP_WHEN_MOVING if load.moves or other_moves else GAP
    return 2 * abs(position - other_position) - load.depth - other_depth >= 2 * gap


class _House:
    """The bars, and what hangs on them so far."""

    def __init__(self, folder):
        bars = house.bars(folder)
        self.out = house.out_of_service(folder)
        self.limit = house.grid_limit(folder)
        self.free = [bar for bar in bars if bar.use == "free"]
        self.own = [bar for bar in bars if bar.use == "house"]
        self.hung = []

    def on_the_grid(self, day):
        return sum(bar.house_load for bar in self.own) + sum(
            hung.load.weight for hung in self.hung if hung.load.stay.meets(day, day))

    def place(self, load):
        """Hangs the load, or says why it can't be hung (section 5)."""
        stay = load.stay
        others = [hung for hung in self.hung if hung.load.stay.meets(stay.first, stay.last)]
        taken = {hung.bar.number for hung in others}

        def serviceable(bar):
            return not any(stay.meets(*time) for time in self.out.get(bar.number, ()))

        def hangs_free(bar):
            return all(_wide_enough(bar.position, load, own.position, own.house_depth, False) for own in self.own) and all(
                _wide_enough(bar.position, load, hung.bar.position, hung.load.depth, hung.load.moves) for hung in others)

        left = [bar for bar in self.free if abs(bar.position - load.at) <= load.give and serviceable(bar)]
        for reason, question in (
            ("no_bar", lambda bar: True),
            ("taken", lambda bar: bar.number not in taken),
            ("too_heavy", lambda bar: _carries(bar, load)),
            ("too_close", hangs_free),
        ):
            left = [bar for bar in left if question(bar)]
            if not left:
                return reason
        if any(self.on_the_grid(day) + load.weight > self.limit for day in _days(stay)):
            return "grid_full"
        self.hung.append(Hung(load, min(left, key=lambda bar: (abs(bar.position - load.at), bar.position))))
        return None


def _days(stay):
    day, last = datetime.date.fromisoformat(stay.first), datetime.date.fromisoformat(stay.last)
    while day <= last:
        yield day.isoformat()
        day += datetime.timedelta(days=1)


# The plan


def _season(folder, name):
    path = Path(folder) / "seasons" / f"{name}.json"
    if not path.is_file():
        raise DataError(f"there is no season {name}")
    data = json.loads(path.read_text(encoding="utf-8"))
    stays = [Stay(stay["show"], stay["from"], stay["to"]) for stay in data["stays"]]
    return data["title"], sorted(stays, key=lambda stay: (stay.first, stay.show))


def _described(load):
    return {"show": load.stay.show, "from": load.stay.first, "to": load.stay.last, "pieces": list(load.pieces)}


def plan(folder, season):
    """The hanging plan of a season as a dict (docs/hanging-plan.md). DataError when there is no such season."""
    title, stays = _season(folder, season)
    stock, fabrics = house.stock(folder), house.fabrics(folder)
    loads = [load for stay in stays for load in _loads(folder, stay, stock, fabrics)]
    floor = _House(folder)
    not_hung = []
    for load in sorted(loads, key=lambda load: load.give > 0):  # keeps the order within both rounds
        reason = floor.place(load)
        if reason:
            not_hung.append({**_described(load), "reason": reason})
    totals = {day: floor.on_the_grid(day) for stay in stays for day in _days(stay)}
    heaviest = min(totals, key=lambda day: (-totals[day], day))
    return {
        "season": title,
        "hung": [
            {"bar": bar.number, "position_cm": bar.position, **_described(load), "load_g": load.weight,
             "blocks": _blocks(load, bar), "moves": load.moves}
            for load, bar in sorted(floor.hung, key=lambda hung: (hung.bar.position, hung.load.stay.first))
        ],
        "not_hung": not_hung,
        "heaviest": {"day": heaviest, "load_g": totals[heaviest]},
    }
