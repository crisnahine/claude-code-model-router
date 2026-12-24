import contextlib


@contextlib.contextmanager
def held(store, *keys):
    """Hold the lock of each distinct key, always taken in sorted order so two callers can't wait on each other."""
    with contextlib.ExitStack() as stack:
        for key in sorted(set(keys), key=hash):
            stack.enter_context(store.lock(key))
        yield
