"""Finding members by what somebody remembers of them (docs/search.md)."""
import re

from .text import comparable

WORD = re.compile(r"[^\W_]+")


def words(text):
    """The words of a text, ready to be compared."""
    return WORD.findall(comparable(text))


def words_of(member):
    return words(f"{member.first_name} {member.surname} {member.town}")


def fits(member, wanted):
    """Whether each wanted word is the beginning of a word of the member."""
    own = words_of(member)
    return all(any(word.startswith(start) for word in own) for start in wanted)


def find(members, typed, former=False):
    """The members that the typed words find, in the order in which they were given."""
    wanted = words(typed)
    if not wanted:
        return []
    return [member for member in members if (former or member.left is None) and fits(member, wanted)]


def shown(member):
    """What a program gets to see of a member that was found."""
    return {"number": member.number, "name": member.name, "club": member.club, "town": member.town,
            "left": str(member.left) if member.left else None}
