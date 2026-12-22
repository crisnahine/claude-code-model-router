"""Reminders for invoices that are not paid."""
from . import mailer


def remind(invoice, address):
    mailer.send(address, f"Invoice {invoice['id']} is due")
    invoice["reminded"] = True


def second_notice(invoice, address):
    if mailer.send(address, f"Second notice for {invoice['id']}"):
        invoice["second_notice"] = True
