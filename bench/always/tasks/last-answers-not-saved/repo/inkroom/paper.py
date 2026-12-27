"""The paper of an exam: its items, and how long an answer to each may be."""
import json
from typing import Dict, NamedTuple


class WrongAnswer(ValueError):
    pass


class Item(NamedTuple):
    id: str
    kind: str  # "gap" for a word or two, "text" for an essay
    longest: int


class Paper(NamedTuple):
    id: str
    title: str
    minutes: int
    items: Dict[str, Item]

    def check(self, item_id, text):
        """The text as it goes on the sheet. Raises WrongAnswer for an item or a text that can't be."""
        item = self.items.get(item_id)
        if item is None:
            raise WrongAnswer(f"{self.id} has no item {item_id}")
        if not isinstance(text, str):
            raise WrongAnswer(f"{item_id}: an answer is a text")
        text = text.replace("\r\n", "\n")
        if item.kind == "gap":
            text = " ".join(text.split())
        if len(text) > item.longest:
            raise WrongAnswer(f"{item_id}: longer than {item.longest} characters")
        return text


def load(path):
    with open(path, encoding="utf-8") as file:
        about = json.load(file)
    items = [Item(one["id"], one["kind"], one["longest"]) for one in about["items"]]
    return Paper(about["id"], about["title"], about["minutes"], {item.id: item for item in items})
