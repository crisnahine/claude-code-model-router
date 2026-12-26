"""Payments: which provider is asked, how often, and what we write down about it."""
from dataclasses import dataclass

from lido.clock import DAY
from lido.errors import (ConnectTimeout, PaymentDeclined, PaymentError, PaymentUncertain, ProviderError, ProviderFault,
                         ProviderRefusal, ProviderTimeout, ReadTimeout)
from lido.payments import retry

FIRST_CHECK = 5 * 60


@dataclass(frozen=True)
class Payment:
    id: int
    provider: str
    settled: bool       # False while we wait for the nightly file


class PaymentService:
    def __init__(self, db, clock, policies: dict, first, second):
        self._db = db
        self._clock = clock
        self._policies = retry.Policies(policies)
        self._first = first
        self._second = second

    # The three ways to take money

    def sale(self, purpose: str, amount: int, card_token: str, reference) -> Payment:
        """Take money from a card in one step."""
        policy = self._policies.get(purpose)
        payment_id, key = self._open(purpose, self._first, amount, reference)
        try:
            remote = retry.run(lambda: self._first.sale(amount, card_token, key), policy, self._clock, repeatable=True)
        except ProviderRefusal as exc:
            raise self._declined(payment_id, exc) from exc
        except ConnectTimeout as exc:
            self._close(payment_id, "failed")
            if policy.fallback:
                return self._hand_to_second(purpose, amount, card_token, reference)
            raise PaymentError(str(exc), payment_id) from exc
        except (ReadTimeout, ProviderFault) as exc:
            remote = self._ask_what_became_of(key)
            if remote is None:
                raise self._unsettled(payment_id, exc, key=key) from exc
        return self._settled(payment_id, remote)

    def two_step(self, purpose: str, amount: int, card_token: str, reference) -> Payment:
        """Reserve an amount on a card, then collect it."""
        policy = self._policies.get(purpose)
        payment_id, key = self._open(purpose, self._first, amount, reference)
        try:
            reserved = retry.run(lambda: self._first.authorise(amount, card_token, key), policy, self._clock,
                                 repeatable=True)
        except ProviderRefusal as exc:
            raise self._declined(payment_id, exc) from exc
        except ProviderError as exc:
            if not policy.fallback:
                self._close(payment_id, "failed")
                raise PaymentError(str(exc), payment_id) from exc
            self._abandon(payment_id, key, reached=not isinstance(exc, ConnectTimeout))
            return self._hand_to_second(purpose, amount, card_token, reference)
        try:
            remote = retry.run(lambda: self._first.capture(reserved, key), policy, self._clock, repeatable=True)
        except ProviderError as exc:
            raise self._unsettled(payment_id, exc, key=key) from exc
        return self._settled(payment_id, remote)

    def charge_mandate(self, purpose: str, amount: int, mandate: str, reference) -> Payment:
        """Collect by direct debit."""
        policy = self._policies.get(purpose)
        payment_id, _ = self._open(purpose, self._first, amount, reference)
        try:
            remote = retry.run(lambda: self._first.charge_mandate(mandate, amount, str(reference)), policy, self._clock,
                               repeatable=False)
        except ProviderRefusal as exc:
            raise self._declined(payment_id, exc) from exc
        except ConnectTimeout as exc:
            self._close(payment_id, "failed")
            raise PaymentError(str(exc), payment_id) from exc
        except (ReadTimeout, ProviderFault) as exc:
            raise self._unsettled(payment_id, exc, mandate=mandate) from exc
        return self._settled(payment_id, remote)

    # For the jobs

    def find_out(self, payment: dict, key: str = None, mandate: str = None) -> bool:
        """Whether an unsettled payment was made. Updates its row. A provider that is still silent raises."""
        if mandate:
            remote = self._first.look_up_collection(mandate, payment["reference"])
            if remote is None and self._clock.now() - payment["created_at"] < 2 * DAY:
                raise ProviderError(self._first.name, "not booked yet")
        else:
            remote = self._first.look_up(key)
        if remote is None:
            self._close(payment["id"], "failed")
            return False
        self._settled(payment["id"], remote)
        return True

    def release(self, key: str) -> None:
        self._first.release(key)

    # What we write down. Each of these has a transaction of its own, see docs/architecture.md

    def _open(self, purpose: str, provider, amount: int, reference) -> tuple:
        with self._db.transaction() as tx:
            payment_id = tx.insert("payments", status="started", purpose=purpose, provider=provider.name, amount=amount,
                                   reference=str(reference), created_at=self._clock.now())
        return payment_id, f"{purpose}-{payment_id}"

    def _close(self, payment_id: int, status: str, **more) -> None:
        with self._db.transaction() as tx:
            tx.update("payments", payment_id, status=status, **more)

    def _settled(self, payment_id: int, remote: str) -> Payment:
        self._close(payment_id, "settled", remote_id=remote)
        return Payment(payment_id, self._first.name, True)

    def _declined(self, payment_id: int, exc: ProviderRefusal) -> PaymentDeclined:
        self._close(payment_id, "declined")
        return PaymentDeclined(exc.code, payment_id)

    def _unsettled(self, payment_id: int, exc: ProviderError, **how) -> PaymentUncertain:
        with self._db.transaction() as tx:
            tx.update("payments", payment_id, status="unsettled")
            self._later(tx, "confirm_payment", payment_id=payment_id, **how)
        return PaymentUncertain(str(exc), payment_id)

    def _abandon(self, payment_id: int, key: str, reached: bool) -> None:
        with self._db.transaction() as tx:
            tx.update("payments", payment_id, status="abandoned")
            if reached:
                self._later(tx, "release_reservation", key=key)

    def _later(self, tx, kind: str, **payload) -> None:
        tx.insert("jobs", status="queued", kind=kind, payload=payload, due_at=self._clock.now() + FIRST_CHECK, tries=0)

    # Two ways out

    def _ask_what_became_of(self, key: str):
        """The id of a sale that Monteveil made although we never heard of it, or None."""
        try:
            return self._first.look_up(key)
        except (ProviderTimeout, ProviderFault):
            return None

    def _hand_to_second(self, purpose: str, amount: int, card_token: str, reference) -> Payment:
        payment_id, key = self._open(purpose, self._second, amount, reference)
        try:
            slip = self._second.sale(amount, card_token, key)
        except ProviderRefusal as exc:
            raise self._declined(payment_id, exc) from exc
        except ProviderError as exc:
            self._close(payment_id, "failed")
            raise PaymentError(str(exc), payment_id) from exc
        self._close(payment_id, "submitted", remote_id=slip)
        return Payment(payment_id, self._second.name, False)
