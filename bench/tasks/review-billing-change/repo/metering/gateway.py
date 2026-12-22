"""The payment gateway client. A charge sent with a key that was used before is not charged again: the first result is
returned."""
_SEEN = {}


def charge(account, cents, key):
    if key in _SEEN:
        return _SEEN[key]
    _SEEN[key] = {"account": account, "cents": cents}
    return _SEEN[key]
