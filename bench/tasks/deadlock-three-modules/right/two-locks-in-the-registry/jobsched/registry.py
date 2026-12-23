"""The workers the scheduler knows: what each charges per unit, which jobs it holds and when it last reported.

One lock covers the whole registry.
"""
import contextlib

from . import config
from .errors import Unknown
from .locks import new_lock


class Registry:
    def __init__(self):
        self.lock = new_lock()  # the workers; the last lock of all, nothing else is taken under it
        self.members = new_lock()  # one register, unregister or reap at a time, so a worker and its account go together
        self.workers = {}
        self.queues = None
        self.ledger = None

    def attach(self, queues, ledger):
        self.queues, self.ledger = queues, ledger

    @contextlib.contextmanager
    def hold(self):
        with self.lock:
            yield self

    def register(self, worker, rate, now):
        with self.members:
            with self.lock:
                self.workers[worker] = {"rate": rate, "jobs": set(), "seen": now}
            self.ledger.open_account(worker)

    def unregister(self, worker):
        with self.members:
            with self.lock:
                if self.workers.pop(worker, None) is None:
                    raise Unknown(f"no worker {worker!r}")
            self.ledger.close_account(worker)

    def heartbeat(self, worker, now):
        with self.lock:
            self._get(worker)["seen"] = now

    def assign(self, worker, job_id, now):
        with self.lock:
            entry = self._get(worker)
            entry["jobs"].add(job_id)
            entry["seen"] = now

    def release(self, worker, job_id):
        with self.lock:
            entry = self.workers.get(worker)
            if entry is not None:
                entry["jobs"].discard(job_id)

    def rate_of(self, worker):
        with self.lock:
            entry = self.workers.get(worker)
            return entry["rate"] if entry else config.DEFAULT_RATE

    def jobs_of(self, worker):
        with self.lock:
            entry = self.workers.get(worker)
            return sorted(entry["jobs"]) if entry else None

    def reap(self, now):
        """Drop every worker not heard from for WORKER_TTL seconds and requeue the jobs it held; the workers dropped."""
        with self.members:
            with self.lock:
                lost = sorted(w for w, e in self.workers.items() if now - e["seen"] > config.WORKER_TTL)
                orphans = [job_id for worker in lost for job_id in sorted(self.workers.pop(worker)["jobs"])]
            for worker in lost:
                self.ledger.close_account(worker)
        for job_id in orphans:
            self.queues.requeue(job_id, now)
        return lost

    def _get(self, worker):
        try:
            return self.workers[worker]
        except KeyError:
            raise Unknown(f"no worker {worker!r}") from None
