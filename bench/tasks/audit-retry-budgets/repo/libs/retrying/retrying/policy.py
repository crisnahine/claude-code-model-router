"""Retry settings for one operation of a client."""
from dataclasses import dataclass, replace

TIMES = ("timeout", "backoff", "max_backoff")


@dataclass(frozen=True)
class RetryPolicy:
    attempts: int = 3
    timeout_seconds: float = 2.0
    backoff_seconds: float = 0.2
    backoff_multiplier: float = 2.0
    max_backoff_seconds: float = 2.0

    def backoff_before(self, attempt):
        """Seconds to wait before attempt number `attempt`; the first retry is attempt 2."""
        delay = self.backoff_seconds * self.backoff_multiplier ** (attempt - 2)
        return min(delay, self.max_backoff_seconds)

    def merged(self, layer):
        """This policy with the keys one settings layer sets laid over it; other keys are left alone."""
        changes = {}
        for key, value in layer.items():
            if key == "attempts":
                changes["attempts"] = int(value)
            elif key == "backoff_multiplier":
                changes[key] = float(value)
            elif key.endswith("_ms") and key[:-3] in TIMES:
                changes[key[:-3] + "_seconds"] = value / 1000
            elif key.endswith("_seconds") and key[:-8] in TIMES:
                changes[key] = float(value)
        if changes.get("attempts", self.attempts) < 1:
            raise ValueError("attempts must be at least 1")
        return replace(self, **changes)
