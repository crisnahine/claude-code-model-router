"""The ladder from config/models.json: each level is a rung, a model and an effort, and a model weaker than a level needs
gets one more effort step there, up to xhigh."""
from __future__ import annotations

from typing import NamedTuple

from .config import DEFAULT_EFFORT, EFFORTS, LEVELS, Level
from .registry import Registry


class Pick(NamedTuple):
    model: str | None
    effort: str | None


def effort(reg: Registry, level: Level) -> str | None:
    """The level's own effort."""
    return reg.levels[level].effort


def model_for(reg: Registry, level: Level) -> str | None:
    """The level's model in the whole registry, before the cap or anything else narrows it."""
    return reg.select(reg.levels[level].needs, reg.by_strength())


def rung(reg: Registry, model: str | None, named_effort: str | None = None) -> Level | None:
    """The level `model` stands for: its lowest rung, or the lowest whose effort reaches `named_effort`."""
    if not model:
        return None
    levels = reg.trusted_levels  # without a project's file, whose raised `needs` would move a model down one
    own = [level for level in LEVELS if reg.select(levels[level].needs, reg.by_strength()) == model]
    if not own:
        own = [level for level in LEVELS if levels[level].needs <= reg.strength(model)][-1:] or [LEVELS[0]]
    if named_effort in EFFORTS:
        wanted = EFFORTS.index(named_effort)
        return next((level for level in own if EFFORTS.index(effort(reg, level) or DEFAULT_EFFORT) >= wanted), own[-1])
    return own[0]


def effort_on(reg: Registry, level: Level, model: str | None) -> str | None:
    """The effort `level` gets on `model`: its own, and one step more on a model weaker than it needs."""
    value = effort(reg, level)
    if model and value in EFFORTS and reg.strength(model) < reg.levels[level].needs:
        step = EFFORTS.index(value)
        value = EFFORTS[step + 1] if step < EFFORTS.index("xhigh") else value
    return value


def pick(reg: Registry, level: Level, usable: list[str], lagging: frozenset = frozenset()) -> Pick:
    """The level's model as a call gets it: the strongest usable one no stronger (`Registry.clamp`), one family up when
    its alias lags, and the effort it runs at."""
    found = model_for(reg, level)
    model = reg.past_lag(reg.clamp(found, usable) if found and usable else None, usable, lagging)
    return Pick(model, effort_on(reg, level, model))
