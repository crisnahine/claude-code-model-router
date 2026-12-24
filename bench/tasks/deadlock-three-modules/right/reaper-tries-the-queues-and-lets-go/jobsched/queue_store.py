"""The queues. Each queue has its own lock, so work on one queue never waits for another queue.

A job's record is changed only while its queue's lock is held. Methods that return a job return a copy.
"""
import contextlib
import itertools

from . import config
from .errors import Unknown
from .jobs import DEAD, DONE, QUEUED, RUNNING, backoff, new_job
from .locks import new_lock


class Queue:
    def __init__(self, name):
        self.name = name
        self.lock = new_lock()
        self.jobs = {}


class QueueStore:
    def __init__(self, names):
        self.queues = {name: Queue(name) for name in names}
        self.where = {}
        self.ids = itertools.count(1)
        self.registry = None
        self.ledger = None

    def attach(self, registry, ledger):
        self.registry, self.ledger = registry, ledger

    def _queue(self, name):
        try:
            return self.queues[name]
        except KeyError:
            raise Unknown(f"no queue {name!r}") from None

    def _of(self, job_id):
        try:
            return self.queues[self.where[job_id]]
        except KeyError:
            raise Unknown(f"no job {job_id!r}") from None

    @contextlib.contextmanager
    def hold(self, name):
        """The queue itself, with its lock held; for a caller that must look at several jobs as one."""
        queue = self._queue(name)
        with queue.lock:
            yield queue

    def submit(self, name, kind, payload, now):
        queue = self._queue(name)
        job = new_job(next(self.ids), name, kind, payload, now)
        with queue.lock:
            queue.jobs[job["id"]] = job
            self.where[job["id"]] = name
        return job["id"]

    def claim(self, name, worker, now):
        """The oldest job that is due, now running on `worker`; None when nothing is due."""
        queue = self._queue(name)
        with queue.lock:
            due = [j for j in queue.jobs.values() if j["state"] == QUEUED and j["run_at"] <= now]
            if not due:
                return None
            job = min(due, key=lambda j: j["id"])
            job["state"], job["worker"] = RUNNING, worker
            self.registry.assign(worker, job["id"], now)
            self.ledger.open_entry(job["id"], worker, self.registry.rate_of(worker), job["units"])
            return dict(job)

    def complete(self, job_id, worker, now):
        queue = self._of(job_id)
        with queue.lock:
            job = queue.jobs[job_id]
            if job["state"] != RUNNING or job["worker"] != worker:
                raise Unknown(f"job {job_id} is not running on {worker!r}")
            job["state"] = DONE
            self.registry.release(worker, job_id)
            self.ledger.charge(job_id, worker, self.registry.rate_of(worker))

    def fail(self, job_id, worker, error, now, fatal=False):
        """Count a failed run: back to the queue after a delay, or dead when the tries are used up or `fatal`."""
        queue = self._of(job_id)
        with queue.lock:
            job = queue.jobs[job_id]
            if job["state"] != RUNNING or job["worker"] != worker:
                raise Unknown(f"job {job_id} is not running on {worker!r}")
            self.registry.release(worker, job_id)
            self._after_failure(job, error, now, fatal)

    def try_hold(self, job_ids):
        """The locks of the queues these jobs are on, all taken, or None and none taken when one of them is busy."""
        held = []
        for name in sorted({self.where[j] for j in job_ids}):
            lock = self.queues[name].lock
            if not lock.acquire(blocking=False):
                for other in held:
                    other.release()
                return None
            held.append(lock)
        return held

    def requeue_held(self, job_id, now):
        """Put a running job whose worker is gone back in its queue, counted as a failed run; the caller has the lock."""
        job = self._of(job_id).jobs[job_id]
        if job["state"] == RUNNING:
            self._after_failure(job, "worker lost", now, False)

    def _after_failure(self, job, error, now, fatal):
        job["tries"] += 1
        job["error"] = str(error)
        job["worker"] = None
        if fatal or job["tries"] >= config.MAX_TRIES:
            job["state"] = DEAD
            self.ledger.void(job["id"])
        else:
            job["state"], job["run_at"] = QUEUED, now + backoff(job["tries"])
            self.ledger.mark_retry(job["id"])

    def state_of(self, job_id):
        queue = self._of(job_id)
        with queue.lock:
            return queue.jobs[job_id]["state"]

    def get(self, job_id):
        queue = self._of(job_id)
        with queue.lock:
            return dict(queue.jobs[job_id])

    def pending(self, name):
        queue = self._queue(name)
        with queue.lock:
            return sum(1 for j in queue.jobs.values() if j["state"] == QUEUED)
