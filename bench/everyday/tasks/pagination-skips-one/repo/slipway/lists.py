"""The lists of the API: where their entries come from, and by what they can be sorted and filtered. docs/lists.md has them for people."""
from dataclasses import dataclass
from typing import Mapping, Optional


@dataclass(frozen=True)
class Sort:
    sql: str
    text: bool = False
    falling: bool = False


@dataclass(frozen=True)
class Listing:
    source: str
    number: str
    fields: Mapping[str, str]
    sorts: Mapping[str, Sort]
    filters: Mapping[str, str]
    first: str

    def sort(self, name) -> Optional[Sort]:
        """`due` for rising order, `-due` for falling."""
        falling = name.startswith("-")
        found = self.sorts.get(name[1:] if falling else name)
        return Sort(found.sql, found.text, falling) if found else None


LISTS = {
    "jobs": Listing(
        source="jobs j JOIN customers c ON c.number = j.customer",
        number="j.number",
        fields={
            "number": "j.number", "boat": "j.boat", "customer": "c.name", "work": "j.work", "status": "j.status",
            "opened": "j.opened", "due": "j.due", "hours": "j.quarters / 4.0",
        },
        sorts={
            "number": Sort("j.number"), "opened": Sort("j.opened"), "due": Sort("j.due"),
            "boat": Sort("j.boat", text=True), "customer": Sort("c.name", text=True),
        },
        filters={"status": "j.status = ?", "customer": "j.customer = ?", "due_before": "j.due < ?"},
        first="number",
    ),
    "parts": Listing(
        source="parts p",
        number="p.number",
        fields={
            "number": "p.number", "name": "p.name", "supplier": "p.supplier", "shelf": "p.shelf", "stock": "p.stock",
            "minimum": "p.minimum", "price": "p.price",
        },
        sorts={
            "number": Sort("p.number"), "name": Sort("p.name", text=True), "shelf": Sort("p.shelf", text=True),
            "stock": Sort("p.stock"), "price": Sort("p.price"),
        },
        filters={"supplier": "p.supplier = ?", "short": "(p.stock < p.minimum) = ?"},
        first="name",
    ),
    "customers": Listing(
        source="customers c",
        number="c.number",
        fields={"number": "c.number", "name": "c.name", "town": "c.town", "phone": "c.phone", "berth": "c.berth"},
        sorts={"number": Sort("c.number"), "name": Sort("c.name", text=True), "town": Sort("c.town", text=True)},
        filters={"town": "c.town = ?"},
        first="name",
    ),
    "invoices": Listing(
        source="invoices i JOIN jobs j ON j.number = i.job JOIN customers c ON c.number = j.customer",
        number="i.number",
        fields={
            "number": "i.number", "job": "i.job", "customer": "c.name", "issued": "i.issued", "total": "i.total", "paid": "i.paid",
        },
        sorts={
            "number": Sort("i.number"), "issued": Sort("i.issued"), "total": Sort("i.total"), "paid": Sort("i.paid"),
            "customer": Sort("c.name", text=True),
        },
        filters={"customer": "j.customer = ?", "open": "(i.paid IS NULL) = ?"},
        first="number",
    ),
}
FLAGS = ("short", "open")
