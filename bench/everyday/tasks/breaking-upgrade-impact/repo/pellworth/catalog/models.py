"""What we sell."""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Dict, List


@dataclass
class Product:
    id: int
    sku: str
    name: str
    category: str
    price: Decimal
    unit: str = "each"
    vat_percent: int = 0
    allergens: List[str] = field(default_factory=list)
    chilled: bool = False

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Product":
        return cls(
            id=row["id"],
            sku=row["sku"],
            name=row["name"],
            category=row["category"],
            price=row["price"],
            unit=row.get("unit") or "each",
            vat_percent=row.get("vat_percent") or 0,
            allergens=sorted(row.get("allergens") or []),
            chilled=bool(row.get("chilled")),
        )

    def as_dict(self) -> Dict[str, Any]:
        """For the product page and everything else that shows one product in full."""
        return {
            "id": self.id,
            "sku": self.sku,
            "name": self.name,
            "category": self.category,
            "price": self.price,
            "unit": self.unit,
            "vat_percent": self.vat_percent,
            "allergens": self.allergens,
            "chilled": self.chilled,
        }

    def as_tile(self) -> Dict[str, str]:
        """For a list: the few things that fit on a tile, all of them text."""
        return {"sku": self.sku, "name": self.name, "price": f"{self.price:.2f}", "unit": self.unit}


def slug(text: str) -> str:
    return "-".join("".join(c if c.isalnum() else " " for c in text.lower()).split())
