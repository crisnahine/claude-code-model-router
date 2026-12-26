"""The taxes under an invoice, one entry per tax class (docs/decisions/0003)."""
from typing import Any, Dict, Iterable, List

from tollbook.catalog import RATE_SCALE, Catalog
from tollbook.money import divide


def taxes(lines: Iterable[Dict[str, Any]], region: str, catalog: Catalog) -> List[Dict[str, Any]]:
    """What is due on `lines` in `region`, in the alphabetical order of the classes."""
    base: Dict[str, int] = {}
    for line in lines:
        tax_class = line["tax_class"]
        base[tax_class] = base.get(tax_class, 0) + line["amount"]
    found = []
    for tax_class, net in sorted(base.items()):
        rate = catalog.rate(region, tax_class)
        found.append({"class": tax_class, "base": net, "rate": rate, "amount": divide(net * rate, RATE_SCALE)})
    return found
