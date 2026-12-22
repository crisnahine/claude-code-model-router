"""Pickup slots: (start, end) pairs in epoch milliseconds, the end not included."""


def build(start, width, count):
    return [(start + i * width, start + (i + 1) * width) for i in range(count)]


def slot_at(slots, t):
    for slot in slots:
        if slot[0] <= t < slot[1]:
            return slot
    return None
