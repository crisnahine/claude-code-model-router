"""Salted password hashes: rounds, salt and hash in one text."""
import hashlib
import hmac
import secrets

from alderwick import config

# Matches no password. Checking against it takes as long as against a real one.
NOBODY = f"{config.PASSWORD_ROUNDS}${'00' * 16}${'00' * 32}"


def _derive(password, salt, rounds):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), rounds).hex()


def hash_password(password):
    salt = secrets.token_hex(16)
    return f"{config.PASSWORD_ROUNDS}${salt}${_derive(password, salt, config.PASSWORD_ROUNDS)}"


def matches(password, hashed):
    if not isinstance(password, str):
        return False
    rounds, salt, wanted = hashed.split("$")
    return hmac.compare_digest(_derive(password, salt, int(rounds)), wanted)
