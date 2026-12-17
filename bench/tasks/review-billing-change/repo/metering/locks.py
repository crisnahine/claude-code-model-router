"""Takes two locks in the order given."""
import contextlib


@contextlib.contextmanager
def both(first, second):
    with first:
        with second:
            yield
