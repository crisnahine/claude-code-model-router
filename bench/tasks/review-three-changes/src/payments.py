"""The card processor. This stand-in keeps its records in memory and behaves as the real service does."""
import itertools
import threading


class Declined(Exception):
    pass


class ProcessorTimeout(Exception):
    """No reply came back. The processor may still have done what it was asked."""


class Processor:
    def __init__(self):
        self.charges = {}
        self.payouts = []
        self.lost_replies = 0
        self._by_key = {}
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def _reply(self, value):
        if self.lost_replies:
            self.lost_replies -= 1
            raise ProcessorTimeout("no reply from the card processor")
        return value

    def charge(self, card, cents, key):
        """Charge a card once per key: a repeated key gets the first charge back."""
        with self._lock:
            charge = self._by_key.get(key)
            if charge is None:
                if not (type(card) is str and card.isdigit() and 12 <= len(card) <= 19):
                    raise Declined("the card was refused")
                charge = {"id": f"ch_{next(self._ids)}", "amount": cents, "paid_back": 0}
                self.charges[charge["id"]] = charge
                self._by_key[key] = charge
            return self._reply(charge)

    def pay_back(self, charge_id, cents, key=None):
        """Pay part or all of a charge back. With a key, a repeated key gets the first payout back; without one, every
        call pays out again."""
        with self._lock:
            if key is not None and key in self._by_key:
                return self._reply(self._by_key[key])
            charge = self.charges[charge_id]
            if charge["paid_back"] + cents > charge["amount"]:
                raise Declined("more than what is left of the charge")
            charge["paid_back"] += cents
            payout = {"id": f"po_{next(self._ids)}", "charge": charge_id, "amount": cents}
            self.payouts.append(payout)
            if key is not None:
                self._by_key[key] = payout
            return self._reply(payout)
