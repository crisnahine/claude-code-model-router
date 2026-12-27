"""Who gets a call, and for what. Everything else goes out as a mail."""
import csv

NO_SOONER = 15  # minutes. Whoever is on the way can't confirm yet


def read_people(path):
    with open(path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def rings(rule):
    """Whether a rule is worth waking somebody. Without air a tank is dead before the morning, so there a warning will do."""
    return rule.level == "alarm" or rule.measure == "oxygen"


def again_at_night(rule):
    """After how many minutes it rings again, or None for never."""
    return None if rule.again is None else max(rule.again, NO_SOONER)


def of_group(people, group):
    """Those who can be called, in the order in which they are."""
    here = [person for person in people if person["group"] == group and person["state"] == "here"]
    return sorted(here, key=lambda person: int(person["turn"]))


def numbers(people, groups, times):
    """The extensions to call when it rings for the first, second ... time: one more of each group every time."""
    found = []
    for group in groups:
        for person in of_group(people, group)[:times]:
            if person["extension"] not in found:
                found.append(person["extension"])
    return found
