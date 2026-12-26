"""Access tokens: signed, good for a few minutes, and in no table."""
import datetime as dt

from alderwick import config
from alderwick.auth import signing
from alderwick.errors import Unauthorized

LIFETIME = dt.timedelta(minutes=config.ACCESS_MINUTES)


def issue(member_id):
    return signing.sign({"purpose": "access", "sub": member_id}, LIFETIME)


def read(token):
    """The id of the member whom an access token was issued to."""
    try:
        facts = signing.read(token)
    except signing.BadSignature as error:
        raise Unauthorized(f"this access token is no good: {error}") from None
    return facts["sub"]
