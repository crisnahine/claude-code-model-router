"""Finds words, tags and links in the text of a note."""
import re

SMALL_WORDS = frozenset("a an and are as at be but by for from has have in is it not of on or so that the then to was "
                        "we when will with you".split())


def words(*texts):
    """The words that a search can find, in small letters."""
    found = set()
    for text in texts:
        for word in re.findall(r"[^\W_]+(?:['’][^\W_]+)?", text.casefold()):
            if word not in SMALL_WORDS:
                found.add(word)
    return found


def tags(body):
    """`#frost` in the text gives the note the tag frost. A # in the middle of a word is none, and neither is #12."""
    return {tag.casefold() for tag in re.findall(r"(?<![\w#])#([^\W\d_][\w-]*)", body)}


def links(body):
    """The titles of other notes in `[[double brackets]]`."""
    return {" ".join(title.split()) for title in re.findall(r"\[\[([^\[\]]+)\]\]", body) if title.strip()}


def first_line(body, longest=72):
    line = next((line.strip() for line in body.splitlines() if line.strip()), "")
    return line if len(line) <= longest else line[:longest - 3].rstrip() + "..."
