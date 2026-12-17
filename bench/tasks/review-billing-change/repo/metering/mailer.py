"""Sends mail. `send` returns False when the address is rejected, and does not raise."""
OUTBOX = []


def send(address, text):
    if "@" not in address:
        return False
    OUTBOX.append((address, text))
    return True
