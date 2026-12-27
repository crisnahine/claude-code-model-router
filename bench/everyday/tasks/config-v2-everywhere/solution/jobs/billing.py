"""Works out the monthly invoices and the fee for paying late."""
import datetime as dt
from decimal import ROUND_HALF_UP, Decimal

from confkit import v2

PENNY = Decimal("0.01")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _hundredths(whole):
    """Pounds from pence, and percent from basis points."""
    return Decimal(whole) / 100


def _pennies(amount):
    return amount.quantize(PENNY, rounding=ROUND_HALF_UP)


class Billing:
    def __init__(self, cfg):
        self._prefix = cfg.text("invoice.prefix")
        self._digits = cfg.integer("invoice.digits")
        self._due = cfg.duration("invoice.due")
        self._smallest = _hundredths(cfg.integer("invoice.smallest_pence"))
        self._vat = {name.lower(): Decimal(points) / 10000 for name, points in cfg.table("vat_bp", "integer").items()}
        self._discounts = [(_hundredths(step.integer("from_pence")), _hundredths(step.integer("discount_bp")))
                           for step in cfg.array("discounts")]
        self._late = None
        if cfg.has("late_fee"):
            most = cfg.integer("late_fee.maximum_pence", unlimited=True)
            self._late = {"grace": cfg.duration("late_fee.grace"), "period": cfg.duration("late_fee.period"),
                          "fixed": _hundredths(cfg.integer("late_fee.fixed_pence")),
                          "percent": _hundredths(cfg.integer("late_fee.percent_bp")),
                          "most": None if most is None else _hundredths(most)}
        self._closed = {dt.date.fromisoformat(day) for day in cfg.texts("calendar.closed")}
        self._weekend = {DAYS.index(day) for day in cfg.texts("calendar.weekend")}
        cfg.done()

    def due_on(self, issued):
        """The last day to pay, moved on to a day on which we are open."""
        day = issued + self._due
        while day.weekday() in self._weekend or day in self._closed:
            day += dt.timedelta(days=1)
        return day

    def discount(self, net):
        """The percentage off for a month's net amount: that of the highest step it reaches."""
        percent = Decimal(0)
        for amount, step in self._discounts:
            if net >= amount:
                percent = step
        return percent

    def invoice(self, number, issued, lines):
        """An invoice as a dict, or None when it is below the smallest amount that we bill. `lines` holds pairs of a net
        amount and the name of its VAT rate."""
        net = sum((Decimal(amount) for amount, _ in lines), Decimal(0))
        keep = (100 - self.discount(net)) / 100
        vat = sum((Decimal(amount) * keep * self._vat[rate.lower()] for amount, rate in lines), Decimal(0))
        net = _pennies(net * keep)
        if net < self._smallest:
            return None
        return {"number": f"{self._prefix}{number:0{self._digits}d}", "net": net, "vat": _pennies(vat),
                "total": net + _pennies(vat), "due": self.due_on(issued)}

    def late_fee(self, total, due, today):
        """The fee on an invoice that is still open today: nothing in the grace time, then a fixed amount and a
        percentage of the total for each period that has begun."""
        if self._late is None or today - due <= self._late["grace"]:
            return Decimal("0.00")
        periods = -((today - due) // -self._late["period"])
        fee = self._late["fixed"] + Decimal(total) * self._late["percent"] / 100 * periods
        if self._late["most"] is not None:
            fee = min(fee, self._late["most"])
        return _pennies(fee)


def load(env, root=None, environ=None):
    return Billing(v2.load("billing", env, root, environ))
