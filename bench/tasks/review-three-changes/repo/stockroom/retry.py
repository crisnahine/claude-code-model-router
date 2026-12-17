"""Try a call to an outside service again when no reply came back."""
import time

from .errors import SupplierDown
from .payments import ProcessorTimeout

SLEEP = time.sleep


def with_retries(call, attempts=3, delay=0.2):
    last = None
    for attempt in range(attempts):
        try:
            return call()
        except (ProcessorTimeout, SupplierDown) as exc:
            last = exc
            SLEEP(delay * 2 ** attempt)
    raise last
