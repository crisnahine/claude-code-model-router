"""Finding a customer when the number isn't at hand."""
import unicodedata

LOOKED_AT = ("ref", "name", "city", "email")


def fold(text):
    """Small letters without accents: "Poznań" and "poznan" are the same to somebody who types."""
    apart = unicodedata.normalize("NFKD", text.replace("ł", "l").replace("Ł", "L"))
    return "".join(letter for letter in apart if not unicodedata.combining(letter)).casefold()


def find(store, text):
    """The customers in which every word of the text appears, those whose name begins with it first."""
    words = fold(text).split()
    if not words:
        return []
    hits = []
    for record in store.all():
        haystack = " ".join(fold(record[field]) for field in LOOKED_AT)
        if all(word in haystack for word in words):
            hits.append((not fold(record["name"]).startswith(words[0]), record["ref"], record))
    return [record for _, _, record in sorted(hits, key=lambda hit: hit[:2])]
