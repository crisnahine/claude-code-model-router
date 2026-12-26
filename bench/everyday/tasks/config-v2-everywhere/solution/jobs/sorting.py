"""Sends each parcel to a chute of the sorting belt. The first rule that fits a parcel decides."""
from decimal import Decimal

from confkit import v2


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
    return None if items is None else {item.lower() for item in items}


class Sorter:
    def __init__(self, cfg):
        self._default = cfg.integer("belt.default_chute")
        self._overflow = cfg.integer("belt.overflow_chute")
        self._wave = cfg.duration("belt.wave")
        self._changeover = cfg.duration("belt.changeover")
        self._capacity = {int(chute): count
                          for chute, count in cfg.table("capacity", "integer", unlimited=True).items()}
        self._rules = [Rule(rule.integer("chute"), _lower(rule.texts("zones", optional=True)),
                            _lower(rule.texts("services", optional=True)), rule.decimal("min_kg", optional=True),
                            rule.decimal("max_kg", optional=True)) for rule in cfg.array("rules")]
        cfg.done()

    def chute(self, parcel):
        """The chute for a parcel, a dict with ref, zone, service and kg."""
        for rule in self._rules:
            if rule.fits(parcel):
                return rule.chute
        return self._default

    def wave(self, parcels):
        """[(ref, chute)] for one wave. A chute that is full passes the rest on to the overflow chute. A chute without
        a capacity, or with an unlimited one, takes them all."""
        filled, plan = {}, []
        for parcel in parcels:
            chute = self.chute(parcel)
            most = self._capacity.get(chute)
            if most is not None and filled.get(chute, 0) >= most:
                chute = self._overflow
            filled[chute] = filled.get(chute, 0) + 1
            plan.append((parcel["ref"], chute))
        return plan

    def wave_starts(self, first, count):
        """When each of `count` waves starts: the belt stops for a changeover between two of them."""
        return [first + n * (self._wave + self._changeover) for n in range(count)]


def load(env, root=None, environ=None):
    return Sorter(v2.load("sorting", env, root, environ))
