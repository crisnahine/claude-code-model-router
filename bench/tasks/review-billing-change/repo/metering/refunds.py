"""Refunds of invoices."""
from . import permissions


def request_refund(user, invoice):
    if not permissions.has(user, "billing:read"):
        raise PermissionError("not allowed")
    invoice["refund_requested"] = True


def issue_refund(user, invoice):
    if not permissions.has(user, "billing:read"):
        raise PermissionError("not allowed")
    invoice["refunded"] = True
