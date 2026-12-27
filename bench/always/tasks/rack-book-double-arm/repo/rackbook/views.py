"""What the commands that read the book print."""
from rackbook.book import Refused
from rackbook.racks import span


def show(book, rack):
    """The arms of a rack, one a line, as the screens have them."""
    if rack not in book.racks:
        raise Refused(f"there is no rack {rack}")
    about, lying = book.racks[rack], book.arms.get(rack, {})
    lines = [f"{rack}: {about['arms']} arms, {about['carries']} kg each"]
    for arm in range(1, about["arms"] + 1):
        lines.append(f"{arm:4d}  {lying.get(str(arm), '-')}")
    return "\n".join(lines)


def stretches(book, rack):
    """(first arm, last arm) of each stretch of free arms."""
    lying, out, first = book.arms.get(rack, {}), [], None
    for arm in range(1, book.racks[rack]["arms"] + 2):
        free = arm <= book.racks[rack]["arms"] and str(arm) not in lying
        if free and first is None:
            first = arm
        elif not free and first is not None:
            out.append((first, arm - 1))
            first = None
    return out


def free(book, length):
    """Where a bundle of this length would find room, the longest stretch first."""
    found = [(first - last, rack, first, last) for rack in book.racks for first, last in stretches(book, rack)
             if last - first + 1 >= span(length)]
    return "\n".join(f"{rack} {first}-{last}" for _, rack, first, last in sorted(found)) or "no room"


def loads(book):
    """The weight on each rack."""
    weights = dict.fromkeys(book.racks, 0)
    for bundle in book.bundles.values():
        weights[bundle["rack"]] += bundle["weight"]
    return "\n".join(f"{rack} {weight} kg" for rack, weight in sorted(weights.items()))
