"""What we sell, at which price and tax: data/plans.json and data/tax_rates.json."""
import json
from pathlib import Path
from typing import Any, Dict, Optional

from tollbook.config import data_folder
from tollbook.errors import CatalogError

RATE_SCALE = 100_000  # a tax rate counts thousandths of a percent: 19 % is 19000


class Catalog:
    def __init__(self, plans: Dict[str, Any], rates: Dict[str, Any]) -> None:
        self._plans, self._addons, self._rates = plans["plans"], plans["addons"], rates

    @classmethod
    def load(cls, folder: Optional[Path] = None) -> "Catalog":
        folder = Path(folder) if folder else data_folder()
        plans = json.loads((folder / "plans.json").read_text(encoding="utf-8"))
        rates = json.loads((folder / "tax_rates.json").read_text(encoding="utf-8"))
        return cls(plans, rates["regions"])

    def _item(self, code: str) -> Dict[str, Any]:
        item = self._plans.get(code) or self._addons.get(code)
        if item is None:
            raise CatalogError(f"no plan or add-on {code!r}")
        return item

    def is_plan(self, code: str) -> bool:
        return code in self._plans

    def is_addon(self, code: str) -> bool:
        return code in self._addons

    def title(self, code: str) -> str:
        return self._item(code)["title"]

    def tax_class(self, code: str) -> str:
        return self._item(code)["tax_class"]

    def price(self, code: str, currency: str, interval: str) -> int:
        """Cents for one seat, or for one add-on, and one whole period."""
        try:
            return self._item(code)["prices"][currency][interval]
        except KeyError:
            raise CatalogError(f"{code!r} has no price in {currency} per {interval}") from None

    def billed_seats(self, code: str, seats: int) -> int:
        """The seats a plan bills: at least its minimum."""
        return max(seats, self._item(code).get("minimum_seats", 1))

    def rate(self, region: str, tax_class: str) -> int:
        try:
            return self._rates[region]["rates"][tax_class]
        except KeyError:
            raise CatalogError(f"no {tax_class!r} tax rate for region {region!r}") from None

    def tax_name(self, region: str) -> str:
        if region not in self._rates:
            raise CatalogError(f"no such tax region: {region!r}")
        return self._rates[region]["name"]
