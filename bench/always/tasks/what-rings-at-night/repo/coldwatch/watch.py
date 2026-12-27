"""Compares the readings of one room with one rule. Time is in minutes."""
from coldwatch import calls

LOADING = 6 * 60  # a blast freezer gets warm whenever it is loaded, and needs this long to be cold again


def patience(rule, row):
    """How long a value may be beyond the limit before anybody is told."""
    return rule.minutes + (LOADING if row["kind"] == "blast" and rule.measure == "temperature" else 0)


class Watch:
    def __init__(self, rule, row):
        self.rule = rule
        self.row = row
        self.forget()

    def forget(self):
        self.since = None  # when the value went beyond the limit
        self.told = None  # when somebody was told last
        self.times = 0  # how often
        self.confirmed = False

    def beyond(self, value):
        return value > self.rule.limit if self.rule.side == "above" else value < self.rule.limit

    def reading(self, now, value, night):
        """Whether somebody has to be told now."""
        if not self.beyond(value):
            self.forget()
            return False
        if self.since is None:
            self.since = now
        if self.confirmed or now - self.since < patience(self.rule, self.row):
            return False
        again = calls.again_at_night(self.rule) if night and calls.rings(self.rule) else self.rule.again
        if self.told is not None and (again is None or now - self.told < again):
            return False
        self.told = now
        self.times += 1
        return True
