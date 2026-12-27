"""Password hashes: PBKDF2 with a salt for each password."""
import hashlib
import hmac
import secrets

ROUNDS = 20_000


def make(password, salt=None):
    salt = salt or secrets.token_hex(8)
    value = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("ascii"), ROUNDS).hex()
    return f"{salt}${value}"


def matches(password, stored):
    salt, _, _ = stored.partition("$")
    return hmac.compare_digest(make(password, salt), stored)
