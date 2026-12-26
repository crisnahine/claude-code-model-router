"""A lease on a depot, so that only one worker asks its printers."""
from . import clock


class Lease:
    def __init__(self, owner, life=15_000):
        self.owner, self.life, self.until = owner, life, clock.now() + life

    def held(self):
        return clock.now() < self.until

    def renew(self):
        """Renew when less than a third is left, but never a lease that has run out. Whether it is held."""
        left = self.until - clock.now()
        if 0 < left < self.life / 3:
            self.until = clock.now() + self.life
        return self.held()

    def wait(self, step=200):
        """Sleep until the lease has run out, a step at a time."""
        while self.held():
            clock.sleep(min(step, self.until - clock.now()))
