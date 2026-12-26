"""Links that let somebody do one thing: reset a password, accept an invitation, read a calendar."""
import datetime as dt

from alderwick.auth import signing
from alderwick.errors import BadRequest


def make(purpose, subject, hours):
    """The last part of a link, for an address or a mail. `subject` is the id of whom or what it is about."""
    return signing.sign({"purpose": purpose, "sub": subject}, dt.timedelta(hours=hours))


def read(text, purpose):
    """The subject of a link that was made for this purpose."""
    try:
        facts = signing.read(text)
    except signing.BadSignature as error:
        raise BadRequest(f"this link is no good: {error}") from None
    if facts["purpose"] != purpose:
        raise BadRequest("this link is for something else")
    return facts["sub"]
