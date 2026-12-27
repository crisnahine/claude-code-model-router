"""Rent, refunds and bank details."""
import logging
import re
from pathlib import Path

from kit import clock as clocks
from kit.audit import Audit
from kit.db import connect, new_id
from kit.errors import Invalid, NotFound, Refused

from .bank import BankError

log = logging.getLogger("payments")

SCHEMA = Path(__file__).with_name("schema.sql")
LARGE_REFUND = 50000  # pence
BANK_FIELDS = ("sort_code", "account_number", "holder")


class Payments:
    def __init__(self, db, trail, bank, clock=clocks.now):
        self.db = db
        self.trail = trail
        self.audit = Audit("payments", trail, clock)
        self.bank = bank
        self.clock = clock

    def open_account(self, tenant_id, rent_pence=0, debit_day=None, **bank):
        """For the import from the old system and for tests. Nothing behind the gateway calls it."""
        with self.db:
            self.db.execute("INSERT INTO accounts (tenant_id, rent_pence, debit_day, sort_code, account_number, holder) "
                            "VALUES (?, ?, ?, ?, ?, ?)",
                            (tenant_id, rent_pence, debit_day, *(bank.get(field) for field in BANK_FIELDS)))

    def _account(self, tenant_id):
        row = self.db.execute("SELECT * FROM accounts WHERE tenant_id = ?", (tenant_id,)).fetchone()
        if row is None:
            raise NotFound("There is no account for this tenant.")
        return row

    # Looking

    def balance(self, caller, tenant_id):
        """In pence. Below zero, the tenant owes us."""
        account = self._account(tenant_id)
        if not caller.owns(tenant_id) and not caller.may("payments.view"):
            self.audit.refused(caller, "account.view", f"tenant:{tenant_id}")
            raise Refused("You can't see this account.")
        return account["balance_pence"]

    def bank_details(self, caller, tenant_id):
        """A dict with sort_code, account_number and holder."""
        account = self._account(tenant_id)
        if not caller.owns(tenant_id) and not caller.may("payments.bank_details"):
            self.audit.refused(caller, "bank_details.view", f"tenant:{tenant_id}")
            raise Refused("You can't see these bank details.")
        if caller.acting_for is not None or not caller.owns(tenant_id):
            self.audit.done(caller, "bank_details.view", f"tenant:{tenant_id}")
        return {field: account[field] for field in BANK_FIELDS}

    # Changing

    def set_bank_details(self, caller, tenant_id, sort_code, account_number, holder):
        account = self._account(tenant_id)
        new = {"sort_code": re.sub(r"[ -]", "", sort_code), "account_number": re.sub(r"[ -]", "", account_number),
               "holder": " ".join(holder.split())}
        if not re.fullmatch(r"[0-9]{6}", new["sort_code"]) or not re.fullmatch(r"[0-9]{8}", new["account_number"]):
            raise Invalid("A sort code has 6 digits and an account number has 8.")
        if caller.acting_for is not None:
            self.audit.refused(caller, "bank_details.change", f"tenant:{tenant_id}", "acting_for")
            raise Refused("Only the tenant can change this. Ask them to do it while you are on the phone.")
        if not caller.owns(tenant_id) and not caller.may("payments.bank_details"):
            self.audit.refused(caller, "bank_details.change", f"tenant:{tenant_id}")
            raise Refused("You can't change these bank details.")
        changed = sorted(field for field in BANK_FIELDS if account[field] != new[field])
        if not changed:
            return
        with self.db:
            self.db.execute("UPDATE accounts SET sort_code = ?, account_number = ?, holder = ? WHERE tenant_id = ?",
                            (new["sort_code"], new["account_number"], new["holder"], tenant_id))
            self.audit.done(caller, "bank_details.change", f"tenant:{tenant_id}", fields=changed)
        log.info("%s has other bank details", tenant_id)

    def record(self, caller, tenant_id, amount_pence, reference):
        """The id of a payment that came in. The bank import calls this for each line of the statement."""
        self._account(tenant_id)
        if amount_pence <= 0:
            raise Invalid("A payment is more than nothing.")
        if not caller.may("payments.record"):
            self.audit.refused(caller, "payment.record", f"tenant:{tenant_id}")
            raise Refused("Only the bank import records payments.")
        with self.db:
            payment_id = new_id(self.db, "P")
            self.db.execute("INSERT INTO payments (id, tenant_id, amount_pence, reference, received_at) "
                            "VALUES (?, ?, ?, ?, ?)",
                            (payment_id, tenant_id, amount_pence, reference, clocks.stamp(self.clock())))
            self.db.execute("UPDATE accounts SET balance_pence = balance_pence + ? WHERE tenant_id = ?",
                            (amount_pence, tenant_id))
            self.audit.done(caller, "payment.record", f"payment:{payment_id}", amount_pence=amount_pence,
                            tenant=f"tenant:{tenant_id}")
        return payment_id

    def refund(self, caller, payment_id, amount_pence, why):
        """Sends money of a payment back through the bank. Returns the refund's id."""
        payment = self.db.execute("SELECT * FROM payments WHERE id = ?", (payment_id,)).fetchone()
        if payment is None:
            raise NotFound("There is no such payment.")
        if not 0 < amount_pence <= payment["amount_pence"] - payment["refunded_pence"]:
            raise Invalid("That is more than what is left of the payment.")
        if not caller.may("payments.refund"):
            self.audit.refused(caller, "payment.refund", f"payment:{payment_id}")
            raise Refused("You can't make refunds.")
        if amount_pence > LARGE_REFUND and not caller.may("payments.refund_large"):
            self.audit.refused(caller, "payment.refund", f"payment:{payment_id}", "over_limit")
            raise Refused("A manager has to make a refund of this size.")
        account = self._account(payment["tenant_id"])
        with self.db:
            refund_id = new_id(self.db, "R")
            self.db.execute("INSERT INTO refunds (id, payment_id, amount_pence, why, status) VALUES (?, ?, ?, ?, 'sent')",
                            (refund_id, payment_id, amount_pence, why))
            details = {"amount_pence": amount_pence, "refund": f"refund:{refund_id}"}
            self.audit.by(caller, "payment.refund", "started", f"payment:{payment_id}", **details)
        try:
            bank_ref = self.bank.pay(account["sort_code"], account["account_number"], account["holder"], amount_pence)
        except BankError as error:
            with self.db:
                self.db.execute("UPDATE refunds SET status = 'failed', error = ? WHERE id = ?", (str(error), refund_id))
            self.audit.by(caller, "payment.refund", "failed", f"payment:{payment_id}", "bank_error", **details)
            raise
        with self.db:
            self.db.execute("UPDATE refunds SET status = 'paid', bank_ref = ? WHERE id = ?", (bank_ref, refund_id))
            self.db.execute("UPDATE payments SET refunded_pence = refunded_pence + ? WHERE id = ?",
                            (amount_pence, payment_id))
            self.db.execute("UPDATE accounts SET balance_pence = balance_pence - ? WHERE tenant_id = ?",
                            (amount_pence, payment["tenant_id"]))
        self.audit.done(caller, "payment.refund", f"payment:{payment_id}", **details)
        return refund_id

    def collect_rent(self, caller, day):
        """Collects the rent by direct debit from the tenants whose day it is, once a month each. `day` is a date.
        Returns {"paid": [...], "failed": [...]} with the tenants' ids. A failure doesn't stop the others."""
        if not caller.may("payments.collect"):
            self.audit.refused(caller, "rent.collect", None)
            raise Refused("Only the nightly run collects rent.")
        month = day.strftime("%Y-%m")
        due = self.db.execute("SELECT * FROM accounts WHERE debit_day = ? AND rent_pence > 0 AND tenant_id NOT IN "
                              "(SELECT tenant_id FROM collections WHERE month = ?) ORDER BY tenant_id",
                              (day.day, month)).fetchall()
        result = {"paid": [], "failed": []}
        for account in due:
            tenant_id, rent = account["tenant_id"], account["rent_pence"]
            with self.db:
                self.db.execute("INSERT INTO collections (tenant_id, month, amount_pence, status) VALUES (?, ?, ?, 'sent')",
                                (tenant_id, month, rent))
                self.audit.by(caller, "rent.collect", "started", f"tenant:{tenant_id}", amount_pence=rent)
            status, text = "paid", None
            try:
                self.bank.collect(account["sort_code"], account["account_number"], account["holder"], rent)
            except BankError as error:
                status, text = "failed", str(error)
                log.warning("the bank didn't collect from %s", tenant_id)
            with self.db:
                self.db.execute("UPDATE collections SET status = ?, error = ? WHERE tenant_id = ? AND month = ?",
                                (status, text, tenant_id, month))
                if status == "paid":
                    self.db.execute("UPDATE accounts SET balance_pence = balance_pence + ? WHERE tenant_id = ?",
                                    (rent, tenant_id))
            if status == "paid":
                self.audit.done(caller, "rent.collect", f"tenant:{tenant_id}", amount_pence=rent)
            else:
                self.audit.by(caller, "rent.collect", "failed", f"tenant:{tenant_id}", "bank_error", amount_pence=rent)
            result[status].append(tenant_id)
        return result


def create(path, trail, bank, **parts):
    return Payments(connect(path, SCHEMA), trail, bank, **parts)
