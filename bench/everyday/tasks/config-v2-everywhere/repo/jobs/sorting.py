"""Sends each parcel to a chute of the sorting belt. The first rule that fits a parcel decides."""
import datetime as dt
from decimal import Decimal

from confkit import v1


class Rule:
    def __init__(self, chute, zones=None, services=None, min_kg=None, max_kg=None):
        self.chute = chute
        self.zones = zones
        self.services = services
        self.min_kg = min_kg
        self.max_kg = max_kg

    def fits(self, parcel):
        kg = Decimal(parcel["kg"])
        return ((self.zones is None or parcel["zone"].lower() in self.zones)
                and (self.services is None or parcel["service"].lower() in self.services)
                and (self.min_kg is None or kg >= self.min_kg)
                and (self.max_kg is None or kg < self.max_kg))


def _lower(items):
    return {item.lower() for item in items}


class Sorter:
    def __init__(self, cfg):
        self._default = int(cfg.number("belt", "default-chute"))
        self._overflow = int(cfg.number("belt", "overflow-chute", 98))
        self._wave = dt.timedelta(minutes=int(cfg.number("belt", "wave", 45)))
        self._changeover = dt.timedelta(seconds=int(cfg.number("belt", "changeover")))
        self._capacity = {int(chute): int(count) for chute, count in cfg.section("capacity").items()}
        self._rules = []
        for name in cfg.names("rule."):
            if not cfg.flag(name, "enabled", True):
                continue
            zones = cfg.items(name, "zones", "")
            services = cfg.items(name, "services", "")
            lightest = cfg.text(name, "min-kg", "")
            heaviest = cfg.text(name, "max-kg", "")
            self._rules.append(Rule(int(cfg.number(name, "chute")), _lower(zones) or None, _lower(services) or None,
                                    Decimal(lightest) if lightest else None, Decimal(heaviest) if heaviest else None))

    def chute(self, parcel):
        """The chute for a parcel, a dict with ref, zone, service and kg."""
        for rule in self._rules:
            if rule.fits(parcel):
                return rule.chute
        return self._default

    def wave(self, parcels):
        """[(ref, chute)] for one wave. A chute that is full passes the rest on to the overflow chute. A chute without
        a capacity, or with 0, takes them all."""
        filled, plan = {}, []
        for parcel in parcels:
            chute = self.chute(parcel)
            most = self._capacity.get(chute, 0)
            if most and filled.get(chute, 0) >= most:
                chute = self._overflow
            filled[chute] = filled.get(chute, 0) + 1
            plan.append((parcel["ref"], chute))
        return plan

    def wave_starts(self, first, count):
        """When each of `count` waves starts: the belt stops for a changeover between two of them."""
        return [first + n * (self._wave + self._changeover) for n in range(count)]


def load(env, root=None, environ=None):
    return Sorter(v1.load("sorting", env, root, environ))
