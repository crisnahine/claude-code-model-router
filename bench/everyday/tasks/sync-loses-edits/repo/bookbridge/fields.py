"""What an entry holds. docs/entries.md describes each field."""
import re

TEXTS = ("name", "farm", "town", "notes")
LISTS = ("phones", "emails", "tags")
ALL = TEXTS + LISTS

COUNTRY = "44"  # for a number that is written without its country


def empty():
    """An entry with nothing in it."""
    return {field: "" if field in TEXTS else [] for field in ALL}


def phone(text):
    """A number as both books keep it: a plus, the country and the digits. "07700 900 118" is +447700900118."""
    digits = re.sub(r"[^\d+]", "", text)
    if digits.startswith("+"):
        digits = digits[1:]
    elif digits.startswith("00"):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = COUNTRY + digits[1:]
    if not re.fullmatch(r"\d{8,15}", digits):
        raise ValueError(f"not a phone number: {text!r}")
    return "+" + digits


def email(text):
    text = text.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s.]+", text):
        raise ValueError(f"not an email address: {text!r}")
    return text


def clean(given):
    """Fields that a person typed, as the books keep them. Fields that weren't given aren't in the result."""
    unknown = set(given) - set(ALL)
    if unknown:
        raise ValueError(f"an entry has no {', '.join(sorted(unknown))}")
    found = {}
    for field, value in given.items():
        if field in TEXTS:
            found[field] = " ".join(value.split()) if field != "notes" else value.strip()
            continue
        make = {"phones": phone, "emails": email, "tags": lambda tag: tag.strip().lower()}[field]
        found[field] = list(dict.fromkeys(make(item) for item in value if item.strip()))
    return found


def spoken(number):
    """A number as people write it here: 07700 900118. One from another country keeps its plus."""
    home = "+" + COUNTRY
    if not number.startswith(home):
        return number
    rest = "0" + number[len(home):]
    return f"{rest[:5]} {rest[5:]}"
