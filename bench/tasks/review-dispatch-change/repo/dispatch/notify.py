"""Sends a message to a customer."""
from .errors import Permanent, Transient


def deliver(msg, gateway):
    try:
        gateway.send(msg)
    except Permanent:
        return "dropped"
    except Transient:
        return "retry"
    return "sent"
