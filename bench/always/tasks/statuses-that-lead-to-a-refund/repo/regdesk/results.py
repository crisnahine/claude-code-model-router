"""Marks and certificates."""
from .statuses import APPEALED, CERTIFIED, FAILED, MARKED, PASSED, SAT
from .store import expect

NEEDED = 60


def enter(store, registration, points):
    """The examiners' points, of 100. After an appeal they come a second time."""
    expect(registration, SAT, APPEALED)
    store.move(registration, MARKED, f"{points} points")


def publish(store, registration, points):
    expect(registration, MARKED)
    store.move(registration, PASSED if points >= NEEDED else FAILED, "published")


def print_certificate(store, registration):
    expect(registration, PASSED)
    store.move(registration, CERTIFIED, "certificate printed")
