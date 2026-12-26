"""The screens in the shops: what the shop has on the floor, and what can be there tomorrow from Halverby."""
from stockroom.errors import UnknownSku
from stockroom.models import SHOP

FLOOR = "SHP"
SUPPLIED_FROM = ("HAL", "HAL-2")
FEW = 3


def _word(pieces):
    if pieces == 0:
        return "none"
    return "few" if pieces <= FEW else "yes"


def screen(sku, levels):
    """The three words on a screen, or None for a code that a visitor scanned and that isn't ours."""
    try:
        floor = levels.get_level(sku, FLOOR, SHOP)
        halls = [levels.get_level(sku, warehouse, SHOP) for warehouse in SUPPLIED_FROM]
    except UnknownSku:
        return None
    return {"sku": sku, "here": _word(floor.available), "tomorrow": _word(sum(level.available for level in halls))}
