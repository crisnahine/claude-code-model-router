"""Reads the bank's answer to our list of refunds: payouts.py DATABASE ANSWER

Each line of ANSWER has the number of a registration and OK or the reason why the money came back."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from regdesk.statuses import REFUND_DUE, REFUND_FAILED, REFUNDED  # noqa: E402
from regdesk.store import Store  # noqa: E402


def book(store, lines):
    for line in lines:
        number, _, answer = line.strip().partition(" ")
        registration = store.get(int(number))
        if registration is None or registration.status != REFUND_DUE:
            print(f"{number}: not on the list", file=sys.stderr)
        elif answer == "OK":
            store.move(registration, REFUNDED, "sent back")
        else:
            store.move(registration, REFUND_FAILED, answer)


if __name__ == "__main__":
    with open(sys.argv[2], encoding="utf-8") as file:
        book(Store(sys.argv[1]), [line for line in file if line.strip()])
