"""The taxes under an invoice, one entry per tax class (docs/decisions/0003)."""
from typing import Any, Dict, Iterable, List

from tollbook.catalog import RATE_SCALE, Catalog
from tollbook.money import divide


def taxes(lines: Iterable[Dict[str, Any]], region: str, catalog: Catalog) -> List[Dict[str, Any]]:
    """What is due on `lines` in `region`, in the alphabetical order of the classes."""
    base: Dict[str, int] = {}
    due: Dict[str, int] = {}
    for line in lines:
        tax_class = line["tax_class"]
        base[tax_class] = base.get(tax_class, 0) + line["amount"]
        due[tax_class] = due.get(tax_class, 0) + divide(line["amount"] * catalog.rate(region, tax_class), RATE_SCALE)
    return [{"class": c, "base": base[c], "rate": catalog.rate(region, c), "amount": due[c]} for c in sorted(base)]
