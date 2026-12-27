"""Passwords, tokens and keys."""
import hashlib
import hmac
import secrets


def new_token():
    return secrets.token_urlsafe(24)


def digest(text, salt):
    return hashlib.pbkdf2_hmac("sha256", text.encode("utf-8"), salt.encode("utf-8"), 2000).hex()


def matches(text, salt, expected):
    return hmac.compare_digest(digest(text, salt), expected)
