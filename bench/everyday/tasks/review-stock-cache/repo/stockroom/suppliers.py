"""Purchase orders for the buyers' list."""
import json
import math
from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class Terms:
    """What a supplier asks for: whole cartons, an order value or not, and how long it takes."""
    supplier: str
    carton: int
    lead_days: int
    minimum_pieces: int


@dataclass(frozen=True)
class PurchaseLine:
    sku: str
    pieces: int


def load_terms(path):
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)
    return {row["supplier"]: Terms(row["supplier"], row["carton"], row["lead_days"], row["minimum_pieces"]) for row in rows}


def pieces_to_buy(suggestion, terms):
    """Up to twice the reorder point, in whole cartons."""
    lacking = 2 * suggestion.reorder_point - suggestion.on_hand
    return max(1, math.ceil(lacking / terms.carton)) * terms.carton


def purchase_orders(suggestions, terms):
    """{supplier: [PurchaseLine]} for each supplier whose lines reach its minimum. The others wait for more lines."""
    by_supplier = defaultdict(list)
    for suggestion in suggestions:
        by_supplier[suggestion.supplier].append(
            PurchaseLine(suggestion.sku, pieces_to_buy(suggestion, terms[suggestion.supplier])))
    return {supplier: lines for supplier, lines in sorted(by_supplier.items())
            if sum(line.pieces for line in lines) >= terms[supplier].minimum_pieces}
