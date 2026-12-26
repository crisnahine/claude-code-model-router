"""Memberships, which are paid by direct debit."""
from dataclasses import dataclass

from lido.clock import DAY, add_months
from lido.errors import Conflict, InvalidRequest, NotFound, PaymentDeclined, PaymentError, PaymentUncertain
from lido.services import mail


@dataclass(frozen=True)
class Renewal:
    id: int
    valid_until: float
    settled: bool


def find(app, membership_id: int, customer_id: int) -> dict:
    with app.db.transaction() as tx:
        return _own(tx, membership_id, customer_id)


def renew(app, membership_id: int, customer_id: int, months: int) -> Renewal:
    """Extend a membership from the day on which it ends."""
    rules = app.settings["memberships"]
    price = rules["prices"].get(str(months))
    if price is None:
        raise InvalidRequest(f"no membership of {months!r} months")
    with app.db.transaction() as tx:
        membership = _own(tx, membership_id, customer_id)
        if membership["status"] != "active" or not membership["mandate_id"]:
            raise Conflict(f"membership {membership_id} is {membership['status']}")
        if membership["valid_until"] - app.clock.now() > rules["renew_from_days_before"] * DAY:
            raise Conflict(f"membership {membership_id} has more than {rules['renew_from_days_before']} days to go")
        renewal_id = tx.insert("renewals", status="pending", membership_id=membership_id, months=months, price=price)
    try:
        payment = app.payments.charge_mandate("membership", price, membership["mandate_id"], renewal_id)
    except PaymentUncertain as exc:
        until = membership["valid_until"] + rules["grace_days"] * DAY
        with app.db.transaction() as tx:
            tx.update("memberships", membership_id, status="grace", valid_until=until)
            tx.update("renewals", renewal_id, payment_id=exc.payment_id)
        return Renewal(renewal_id, until, settled=False)
    except PaymentError as exc:
        with app.db.transaction() as tx:
            status = "refused" if isinstance(exc, PaymentDeclined) else "failed"
            tx.update("renewals", renewal_id, status=status, payment_id=exc.payment_id)
        raise
    return finish(app, renewal_id, payment.id)


def finish(app, renewal_id: int, payment_id: int) -> Renewal:
    """The money is there: extend the membership and tell the member."""
    with app.db.transaction() as tx:
        renewal = tx.get("renewals", renewal_id)
        membership = tx.get("memberships", renewal["membership_id"])
        ends = membership["valid_until"]
        if membership["status"] == "grace":
            ends -= app.settings["memberships"]["grace_days"] * DAY
        until = add_months(ends, renewal["months"])
        tx.update("renewals", renewal_id, status="done", payment_id=payment_id)
        tx.update("memberships", membership["id"], status="active", valid_until=until)
        customer = tx.get("customers", membership["customer_id"])
        mail.queue(tx, "membership_renewed", customer["email"], valid_until=until, price=renewal["price"])
    return Renewal(renewal_id, until, settled=True)


def cancel(app, membership_id: int, customer_id: int) -> dict:
    """It stays valid until its last day, and isn't renewed again."""
    with app.db.transaction() as tx:
        membership = _own(tx, membership_id, customer_id)
        if membership["status"] in ("cancelled", "lapsed"):
            raise Conflict(f"membership {membership_id} is {membership['status']}")
        tx.update("memberships", membership_id, status="cancelled", mandate_id=None)
        return tx.get("memberships", membership_id)


def _own(tx, membership_id: int, customer_id: int) -> dict:
    membership = tx.get("memberships", membership_id)
    if membership["customer_id"] != customer_id:
        raise NotFound(f"membership {membership_id} isn't theirs")
    return membership
