"""Charges an account for an invoice."""
import time

from . import gateway, retry


def charge_invoice(account, invoice_id, cents):
    key = f"{account}:{invoice_id}"
    return retry.with_retries(lambda: gateway.charge(account, cents, key=key))


def charge_now(account, cents):
    return retry.with_retries(lambda: gateway.charge(account, cents, key=f"{account}:{int(time.time())}"))
