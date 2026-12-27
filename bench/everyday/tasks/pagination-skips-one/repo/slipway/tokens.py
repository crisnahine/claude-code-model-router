"""The tokens in `next`. To whoever gets one it is a word without a meaning."""
import base64
import binascii
import json

from slipway.errors import bad


def make(listing, sort, value, number):
    """A token for the place after the entry with this value of the sort and this number."""
    text = json.dumps([listing, sort, value, number], ensure_ascii=False, separators=(",", ":"))
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


def read(token, listing, sort):
    """The value and the number that a token was made with. It has to be one for this list in this order."""
    try:
        found = json.loads(base64.b64decode(token.encode("ascii") + b"=" * (-len(token) % 4), b"-_", validate=True))
    except (UnicodeError, binascii.Error, ValueError, RecursionError):
        found = None
    if not isinstance(found, list) or len(found) != 4 or type(found[3]) is not int or not isinstance(found[2], (str, int, type(None))):
        raise bad("bad_token", "This isn't a token of ours. Start with the first page.")
    if found[:2] != [listing, sort]:
        raise bad("bad_token", "The token belongs to another list or another order. Start with the first page.")
    return found[2], found[3]
