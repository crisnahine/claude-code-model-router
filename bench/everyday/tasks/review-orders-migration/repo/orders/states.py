"""The states of an order and the steps between them (docs/states.md)."""
from typing import Dict, FrozenSet

FROM_STATUS: Dict[str, str] = {
    "new": "placed",
    "paid": "paid",
    "hold": "on_hold",
    "picking": "packing",
    "sent": "shipped",
    "done": "delivered",
    "void": "cancelled",
    "returned": "refunded",
}
TO_STATUS: Dict[str, str] = {state: status for status, state in FROM_STATUS.items()}

STEPS: Dict[str, FrozenSet[str]] = {
    "placed": frozenset({"paid", "on_hold", "cancelled"}),
    "paid": frozenset({"packing", "on_hold", "refunded"}),
    "on_hold": frozenset({"paid", "cancelled", "refunded"}),
    "packing": frozenset({"shipped", "on_hold", "refunded"}),
    "shipped": frozenset({"delivered", "refunded"}),
    "delivered": frozenset({"refunded"}),
    "cancelled": frozenset(),
    "refunded": frozenset(),
}


class StepNotAllowed(Exception):
    def __init__(self, number: str, state: str, wanted: str) -> None:
        super().__init__(f"order {number} is {state} and can't become {wanted}")
        self.number, self.state, self.wanted = number, state, wanted


def check_step(number: str, state: str, wanted: str) -> None:
    if wanted not in STEPS[state]:
        raise StepNotAllowed(number, state, wanted)
