"""What a field may hold (docs/import-rules.md, section 3). Each rule takes the text of a cell and what it needs besides,
and returns the value for the record, or raises Refused with the code of the problem."""
import re
from datetime import date

from tradebook import tables

CURRENCIES = ("CZK", "DKK", "EUR", "GBP", "PLN", "SEK")
TERMS = ("0", "14", "30", "60")
HOME = "NL"
MOST_CREDIT = {"company": 250_000_00, "person": 5_000_00}
CREDIT_FOR_60_DAYS = 5_000_00
SHAPE = {"9": "[0-9]", "A": "[A-Z]", "X": "[A-Z0-9]"}
DOMAIN = re.compile(r"[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
ISO_DAY = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
DAY_FIRST = re.compile(r"([0-9]{1,2})([./])([0-9]{1,2})\2([0-9]{4})")
POLISH_WEIGHTS = (6, 5, 7, 2, 3, 4, 5, 6, 7)


class Refused(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def compact(text):
    """For numbers that people write with all sorts of marks: no spaces, dots and hyphens, and capitals."""
    return re.sub(r"[ .-]", "", text).upper()


def text(value, longest):
    if len(value) > longest:
        raise Refused("too_long")
    return value


def one_of(value, choices, change=str.lower):
    if change(value) not in choices:
        raise Refused("bad_value")
    return change(value)


def country(value):
    for code, entry in tables.countries().items():
        if value.lower() in [code.lower()] + [name.lower() for name in entry["names"]]:
            if not entry["served"]:
                raise Refused("not_served")
            return code
    raise Refused("unknown_country")


def _fits(value, shape):
    return re.fullmatch("".join(SHAPE.get(mark, re.escape(mark)) for mark in shape), value) is not None


def postcode(value, country_code):
    plain = compact(value)
    for shape in tables.countries()[country_code]["postcode_shapes"]:
        if _fits(plain, re.sub("[ -]", "", shape)):
            marks = iter(plain)
            return "".join(mark if mark in " -" else next(marks) for mark in shape)
    raise Refused("bad_postcode")


def email(value):
    before, at, domain = value.partition("@")
    if not at or not before or " " in value or not DOMAIN.fullmatch(domain):
        raise Refused("bad_email")
    return f"{before}@{domain.lower()}"


def phone(value, country_code):
    if value.startswith(("+", "00")):
        value = value.replace("(0)", "", 1)
    number = re.sub(r"[ ./()-]", "", value)
    if number.startswith("00"):
        number = "+" + number[2:]
    if not number.startswith("+"):
        entry = tables.countries()[country_code]
        if entry["trunk"] and number.startswith(entry["trunk"]):
            number = number[1:]
        number = f"+{entry['calling_code']}{number}"
    if not re.fullmatch(r"\+[0-9]{8,15}", number):
        raise Refused("bad_phone")
    return number


def _belgian(digits):
    return int(digits[8:]) == 97 - int(digits[:8]) % 97


def _polish(digits):
    return sum(int(digit) * weight for digit, weight in zip(digits, POLISH_WEIGHTS)) % 11 == int(digits[9])


def vat_id(value, country_code):
    entry, plain = tables.countries()[country_code], compact(value)
    if not plain.startswith(entry["vat_prefix"]):
        raise Refused("vat_country")
    rest = plain[2:]
    if not any(_fits(rest, shape) for shape in entry["vat_shapes"]):
        raise Refused("bad_vat_id")
    check = {"BE": _belgian, "PL": _polish}.get(country_code)
    if check and not check(rest):
        raise Refused("bad_vat_id")
    return plain


def needs_vat_id(kind, country_code):
    return kind == "company" and country_code != HOME and tables.countries()[country_code]["eu"]


def amount(value, separator):
    """Cents. The marks go with the separator of the file."""
    group, decimal = (r"\.", ",") if separator == ";" else (",", r"\.")
    value = value[1:].lstrip(" ") if value.startswith("€") else value[:-1].rstrip(" ") if value.endswith("€") else value
    match = re.fullmatch(rf"([0-9]+|[0-9]{{1,3}}(?:{group}[0-9]{{3}})+)(?:{decimal}([0-9]{{1,2}}))?", value)
    if not match:
        raise Refused("bad_amount")
    return int(re.sub("[.,]", "", match.group(1))) * 100 + int((match.group(2) or "").ljust(2, "0"))


def day(value):
    """The date as text, 2026-03-07."""
    match = ISO_DAY.fullmatch(value)
    if match:
        year, month, day_ = match.groups()
    else:
        match = DAY_FIRST.fullmatch(value)
        if not match:
            raise Refused("bad_date")
        day_, _, month, year = match.groups()
    try:
        return date(int(year), int(month), int(day_)).isoformat()
    except ValueError:
        raise Refused("bad_date") from None
