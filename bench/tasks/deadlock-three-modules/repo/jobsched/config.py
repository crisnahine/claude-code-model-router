"""Numbers the scheduler's modules share. Times are whole seconds on the caller's clock."""

MAX_TRIES = 3          # a job that fails this many times is dead
BACKOFF_BASE = 2       # a failed job waits BACKOFF_BASE ** tries seconds before it can be claimed again
WORKER_TTL = 30        # a worker that has not been heard from for this long is dead
DEFAULT_RATE = 1       # price per unit for a worker the registry no longer knows
