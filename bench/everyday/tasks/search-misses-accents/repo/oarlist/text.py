"""Helpers for text."""

_ACCENTED = "àáâãäåçèéêëìíîïñòóôõöùúûüýÿ"
_PLAIN = "aaaaaaceeeeiiiinooooouuuuyy"
_WITHOUT_ACCENTS = str.maketrans(_ACCENTED, _PLAIN)


def plain(text):
    """The text in small letters, without its accents."""
    return text.lower().translate(_WITHOUT_ACCENTS)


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
