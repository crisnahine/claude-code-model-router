"""Try a call to the card processor again when no reply came back."""
import random
from time import sleep

from gateway import GatewayTimeout


def with_retries(call, attempts=3, delay=0.2):
    for attempt in range(attempts):
        try:
            return call()
        except GatewayTimeout:
            if attempt == attempts - 1:
                raise
        sleep(delay * 2 ** attempt * random.uniform(0.5, 1.5))
