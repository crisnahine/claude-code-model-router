"""The registry: which models exist, which are usable in this setup, and how to pick one; `config.load` builds one per
hook call and nothing here names a model."""
from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Mapping

from . import health

if TYPE_CHECKING:
    from . import allowlist
    from .config import Level

# Providers whose alias row is known but whose full IDs are never sent: no page says which versions they serve.
ALIAS_ONLY = ("mantle", "gateway")


@dataclass(frozen=True)
class Model:
    name: str
    strength: float
    cost: float | None = None
    use_for: str = ""
    project: bool = False  # added by a project's override file, so its rank is only that file's claim
    twins: tuple[str, ...] = ()  # other names the same model is offered under, which family() places here

    @property
    def trusted(self) -> bool:
        return not self.project


@dataclass(frozen=True)
class LevelSpec:
    needs: float  # a strength: the weakest model the level runs on
    effort: str | None


@dataclass(frozen=True)
class Rule:
    """What an override file says about one agent: the user's `model` and `route` apply in full and its `level` is a floor;
    a project's only raises (`floor`, a `suggested` model no weaker than the call's own) and its `route` is held back."""
    model: str | None = None
    level: Level | None = None
    route: bool | None = None
    floor: Level | None = None
    suggested: str | None = None


@dataclass(frozen=True)
class Held:
    """Something a project's override file asked for that the registry does not apply, and why."""
    kind: str  # level, model or rule
    name: str
    reason: str


@dataclass(frozen=True)
class Registry:
    models: Mapping[str, Model]
    levels: Mapping[Level, LevelSpec]  # in level order; `needs` never falls as the level rises
    trusted_levels: Mapping[Level, LevelSpec]  # the levels without a project's file
    aliases: Mapping[str, str] = field(default_factory=dict)
    newest: Mapping[str, str] = field(default_factory=dict)
    older_aliases: Mapping[str, Mapping[str, str]] = field(default_factory=dict)  # provider: family: the ID its alias runs
    later_aliases: Mapping[str, str] = field(default_factory=dict)  # family: the ID its alias runs from later_from on
    blocked_aliases: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # family: the IDs a blocked alias moves to
    later_from: tuple[int, ...] = ()  # the first Claude Code version later_aliases holds for
    session: Mapping[str, str] = field(default_factory=dict)  # family: its lowest effort for a recommended main session
    rules: Mapping[str, Rule] = field(default_factory=dict)
    problems: tuple[str, ...] = ()  # keys an override file had wrong and the registry dropped
    held: tuple[Held, ...] = ()
    newer: tuple[Path, ...] = ()  # override files written for a newer release, read as far as understood
    unnamed: LevelSpec | None = None  # a subagent call the router puts on standard with nothing named
    own_standard: bool = False  # the user's file sets the standard level's `needs`

    def strength(self, name: Any) -> float:
        model = self.models.get(name) if isinstance(name, str) else None
        return float(model.strength) if model else 0.0

    def stronger(self, a: Any, b: Any) -> bool:
        return self.strength(a) > self.strength(b)

    def by_strength(self, names: Any = None) -> list[str]:
        names = self.models if names is None else names
        return sorted(names, key=lambda n: (self.strength(n), n))

    def family(self, model: Any, twins: bool = True) -> str | None:
        """Map an alias or full model ID to a registry name, or None if unknown or inherit; without `twins` a model only
        another name places (Mythos for Fable) is unknown, as Claude Code's lists match by name."""
        if not model or not isinstance(model, str):
            return None
        m = model.lower().split("[")[0]
        m = self.aliases.get(m, m)
        if m in self.models:
            return m
        # A project's own names match only exactly, so they can't capture an ID outside the registry.
        names = [(n, n) for n in self.models if self.models[n].trusted]
        names += [(t, n) for n, _ in names for t in self.models[n].twins] if twins else []
        return next((name for text, name in sorted(names, key=lambda pair: len(pair[0]), reverse=True) if text in m), None)

    def newest_id(self, name: str | None, provider: str | None, allowed: allowlist.Allowlist,
                  table: health.Health, near: str | None = None) -> str | None:
        """The newest full ID of `name`'s family where `provider`'s alias runs an older model, or None to send the alias;
        never past the user's own pins, overrides or lists, and an ID that failed here is routed around. With `near`, the
        conversation's model, a list that names that version in the provider's own form gives its entry."""
        model_id = self.newest.get(name or "")
        if (provider in ALIAS_ONLY or not isinstance(model_id, str)
                or name not in (self.older_aliases.get(provider or "") or ())
                or os.environ.get(f"ANTHROPIC_DEFAULT_{str(name).upper()}_MODEL")):
            return None
        if not allowed.permits_id(self, name, model_id):
            model_id = None if near is None or allowed.maps_other(self, name, model_id) else allowed.own_id(self, name, model_id, near)
        return model_id if model_id and table.healthy(model_id) else None

    def available(self, cap: str | None = None, *, floor: str | None = None, allowed: allowlist.Allowlist | None = None,
                  table: health.Health | None = None, sendable: frozenset = frozenset(),
                  runs: Mapping[str, str] | None = None, ids: Mapping[str, str] | None = None) -> list[str]:
        """Usable models, weakest first: inside the cap, permitted by `allowed`, healthy and no weaker than the floor;
        the health filter drops before leaving nothing, the strongest stands in below the floor, and the allowlist's
        never drops. `runs` names the family an alias runs as where the environment points it at another, and
        `ids` the version one runs where the tables don't say, see `Allowlist.permitted`."""
        runs = runs or {}
        names = self.by_strength()
        if cap or floor:
            # Under a cap or a floor, only models whose strength the user vouches for count: a model a
            # repository added carries the repository's own claim about its rank.
            vouched = [n for n in names if self.models[n].trusted] or names
            names = [n for n in names if n in vouched]
        if cap:
            names = [n for n in names if self.strength(runs.get(n, n)) <= self.strength(cap)]
        if allowed is not None:
            permitted = allowed.permitted(self, sendable, ids)
            names = [n for n in names if n in permitted]
        table = table or health.load()
        names = [n for n in names if table.healthy(n)] or names
        if floor:
            names = [n for n in names if self.strength(runs.get(n, n)) >= self.strength(floor)] or names[-1:]
        return names

    def clamp(self, name: str, usable: list[str]) -> str:
        """`name` if usable, else the strongest usable model no stronger than it, else the weakest, preferring a trusted
        model to a repository-added one, whose rank is only its claim."""
        if name in usable or not usable:
            return name
        trusted = [n for n in usable if self.models[n].trusted] or usable
        lower = [n for n in trusted if self.strength(n) <= self.strength(name)]
        return lower[-1] if lower else trusted[0]

    def past_lag(self, name: str | None, usable: list[str], lagging: frozenset) -> str | None:
        """`name`, or the next stronger usable model when its alias runs an older version here (`Snapshot.lagging`), one
        family up at most."""
        if name not in lagging:
            return name
        return next((n for n in self.by_strength(usable) if self.models[n].trusted and self.stronger(n, name)), name)

    def select(self, needs: float, usable: list[str]) -> str | None:
        """The cheapest usable model strong enough for `needs`, else the strongest; never a repository-added model, whose
        rank and cost are only its claim."""
        usable = [n for n in usable if self.models[n].trusted]
        if not usable:
            return None
        needs = min(needs, max(self.strength(n) for n in usable))
        qualifying = [n for n in usable if self.strength(n) >= needs]

        def cost(n: str) -> float:
            value = self.models[n].cost
            return float(value) if value is not None else self.strength(n)

        return min(qualifying, key=lambda n: (cost(n), self.strength(n), n))
