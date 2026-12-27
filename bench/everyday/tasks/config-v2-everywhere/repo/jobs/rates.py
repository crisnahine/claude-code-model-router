"""Prices a parcel for the web shop and for the counter."""
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from confkit import v1

PENNY = Decimal("0.01")
ROUNDINGS = {"up": ROUND_CEILING, "nearest": ROUND_HALF_UP}


class UnknownZone(LookupError):
    pass


class UnknownExtra(LookupError):
    pass


class Rates:
    def __init__(self, cfg):
        self._currency = cfg.text("pricing", "currency", "GBP")
        self._base = cfg.number("pricing", "base-charge")
        self._minimum = cfg.number("pricing", "minimum-charge")
        self._maximum = cfg.number("pricing", "maximum-charge", 0)
        self._per_kg = cfg.number("pricing", "per-kg")
        self._step = cfg.number("pricing", "weight-step", "0.5")
        self._fuel = cfg.number("pricing", "fuel-surcharge")
        self._rounding = cfg.text("pricing", "rounding", "nearest")
        if self._rounding not in ROUNDINGS:
            raise v1.ConfigError(f"rates: no rounding is called {self._rounding!r}")
        self._divisor = None
        if cfg.flag("volumetric", "enabled", False):
            self._divisor = cfg.number("volumetric", "divisor", "5000")
        self._zones = {zone: Decimal(factor) for zone, factor in cfg.section("zones").items()}
        self._extras = {name: Decimal(price) for name, price in cfg.section("extras").items()}
        self._accounts = {number: Decimal(percent) for number, percent in cfg.section("accounts").items()}

    def chargeable_kg(self, kg, size_cm):
        """The weight that we charge for: the real or the volumetric one, up to the next step."""
        kg = Decimal(kg)
        if self._divisor:
            length, width, height = (Decimal(side) for side in size_cm)
            kg = max(kg, length * width * height / self._divisor)
        steps = (kg / self._step).to_integral_value(ROUND_CEILING)
        return steps * self._step

    def zone_factor(self, zone):
        try:
            return self._zones[zone.lower()]
        except KeyError:
            raise UnknownZone(zone) from None

    def quote(self, kg, size_cm, zone, extras=(), account=None):
        """A dict with currency, kg (the chargeable weight) and total."""
        weight = self.chargeable_kg(kg, size_cm)
        transport = (self._base + self._per_kg * weight) * self.zone_factor(zone)
        charge = transport * (100 + self._fuel) / 100
        if account is not None and account in self._accounts:
            charge -= transport * self._accounts[account] / 100
        charge = max(charge, self._minimum)
        if self._maximum:
            charge = min(charge, self._maximum)
        for name in extras:
            if name.lower() not in self._extras:
                raise UnknownExtra(name)
            charge += self._extras[name.lower()]
        return {"currency": self._currency, "kg": weight,
                "total": charge.quantize(PENNY, rounding=ROUNDINGS[self._rounding])}


def load(env, root=None, environ=None):
    return Rates(v1.load("rates", env, root, environ))
