"""Card codes and the lists for the gates (docs/cards.md)."""
import re

from .text import plain

LETTERS = 4
CHECK_LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"
CODE = re.compile(r"([A-Z]{4})-([0-9]{4})-([A-Z])")


def has_card(member):
    return member.kind != "friend"


def _letters(surname):
    """The four letters that stand for a surname on a card."""
    letters = [c if "a" <= c <= "z" else "x" for c in plain(surname) if c.isalpha()]
    return "".join(letters[:LETTERS]).upper().ljust(LETTERS, "X")


def _check_letter(text):
    total = sum(place * ord(c) for place, c in enumerate(text, 1))
    return CHECK_LETTERS[total % len(CHECK_LETTERS)]


def code(member):
    """The code on a member's card, such as HALV-0105-Y."""
    letters, digits = _letters(member.surname), member.number[1:]
    return f"{letters}-{digits}-{_check_letter(letters + digits)}"


def gate_list(members):
    """(number, code) of everybody who may open the gates."""
    return [(member.number, code(member)) for member in members if has_card(member) and member.left is None]


def holder(members, text):
    """The member whom a card belongs to and whom the gates let in, or None. A misread card is nobody's."""
    read = CODE.fullmatch(text.strip().upper())
    if not read or _check_letter(read[1] + read[2]) != read[3]:
        return None
    for member in members:
        if member.number == f"M{read[2]}" and has_card(member) and member.left is None:
            return member if code(member) == read[0] else None
    return None
