"""Prices a parcel for the web shop and for the counter."""
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from confkit import v2

PENNY = Decimal("0.01")
ROUNDINGS = {"up": ROUND_CEILING, "nearest": ROUND_HALF_UP}


def _pounds(pence):
    return Decimal(pence) / 100


def _percent(basis_points):
    return Decimal(basis_points) / 100


class UnknownZone(LookupError):
    pass


class UnknownExtra(LookupError):
    pass


class Rates:
    def __init__(self, cfg):
        self._currency = cfg.text("pricing.currency")
        self._base = _pounds(cfg.integer("pricing.base_charge_pence"))
        self._minimum = _pounds(cfg.integer("pricing.minimum_charge_pence"))
        maximum = cfg.integer("pricing.maximum_charge_pence", unlimited=True)
        self._maximum = None if maximum is None else _pounds(maximum)
        self._per_kg = cfg.decimal("pricing.per_kg")
        self._step = cfg.decimal("pricing.weight_step_kg")
        self._fuel = _percent(cfg.integer("pricing.fuel_surcharge_bp"))
        self._rounding = cfg.text("pricing.rounding")
        if self._rounding not in ROUNDINGS:
            raise v2.ConfigError(f"rates: no rounding is called {self._rounding!r}")
        self._divisor = cfg.integer("volumetric.divisor") if cfg.has("volumetric") else None
        self._zones = {zone.lower(): factor for zone, factor in cfg.table("zones", "decimal").items()}
        self._extras = {name.lower(): _pounds(pence) for name, pence in cfg.table("extras_pence", "integer").items()}
        self._accounts = {number: _percent(points) for number, points in cfg.table("accounts_bp", "integer").items()}
        cfg.done()

    def chargeable_kg(self, kg, size_cm):
        """The weight that we charge for: the real or the volumetric one, up to the next step."""
        kg = Decimal(kg)
        if self._divisor is not None:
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
        if self._maximum is not None:
            charge = min(charge, self._maximum)
        for name in extras:
            if name.lower() not in self._extras:
                raise UnknownExtra(name)
            charge += self._extras[name.lower()]
        return {"currency": self._currency, "kg": weight,
                "total": charge.quantize(PENNY, rounding=ROUNDINGS[self._rounding])}


def load(env, root=None, environ=None):
    return Rates(v2.load("rates", env, root, environ))
