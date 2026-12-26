"""Helpers for text."""
import unicodedata

_ACCENTED = "àáâãäåçèéêëìíîïñòóôõöùúûüýÿ"
_PLAIN = "aaaaaaceeeeiiiinooooouuuuyy"
_WITHOUT_ACCENTS = str.maketrans(_ACCENTED, _PLAIN)


def plain(text):
    """The text in small letters, without its accents."""
    return text.lower().translate(_WITHOUT_ACCENTS)


# Letters that Unicode doesn't take apart, and what the search counts them as (docs/search.md).
_COUNTS_AS = str.maketrans({"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ı": "i"})


def comparable(text):
    """The text as the search compares it, however its letters were written."""
    letters = unicodedata.normalize("NFD", text.casefold())
    return "".join(c for c in letters if not unicodedata.combining(c)).translate(_COUNTS_AS)


def euros(cents):
    """An amount as we print it, such as 1,240.50."""
    return f"{cents // 100:,}.{cents % 100:02}"


def listed(words):
    """Words as a sentence has them: "a, b and c"."""
    words = list(words)
    if len(words) < 2:
        return "".join(words)
    return f"{', '.join(words[:-1])} and {words[-1]}"


def count(number, one, many=None):
    """A number with its noun, such as "1 member" or "3 members"."""
    return f"{number} {one if number == 1 else many or one + 's'}"
