"""The scheduler: one object that owns the queues, the worker registry and the ledger and runs jobs through handlers."""
from . import handlers
from .errors import Fatal, Retry
from .ledger import Ledger
from .queue_store import QueueStore
from .registry import Registry


class Scheduler:
    def __init__(self, queues):
        self.queues = QueueStore(queues)
        self.registry = Registry()
        self.ledger = Ledger()
        self.queues.attach(self.registry, self.ledger)
        self.registry.attach(self.queues, self.ledger)
        self.ledger.attach(self.queues, self.registry)

    def submit(self, queue, kind, payload, now):
        if kind not in handlers.HANDLERS:
            raise Fatal(f"no handler for {kind!r}")
        return self.queues.submit(queue, kind, payload, now)

    def claim(self, queue, worker, now):
        return self.queues.claim(queue, worker, now)

    def complete(self, job_id, worker, now):
        self.queues.complete(job_id, worker, now)

    def fail(self, job_id, worker, error, now, fatal=False):
        self.queues.fail(job_id, worker, error, now, fatal)

    def run_one(self, queue, worker, now):
        """Claim the next due job and run its handler; returns (job id, result) or None when nothing is due. A handler
        that raises Retry or Fatal fails the job and its result is None."""
        job = self.claim(queue, worker, now)
        if job is None:
            return None
        try:
            result = handlers.HANDLERS[job["kind"]].run(self, job)
        except Retry as exc:
            self.fail(job["id"], worker, exc, now)
            return job["id"], None
        except Fatal as exc:
            self.fail(job["id"], worker, exc, now, fatal=True)
            return job["id"], None
        self.complete(job["id"], worker, now)
        return job["id"], result

    def register_worker(self, worker, rate, now):
        self.registry.register(worker, rate, now)

    def unregister_worker(self, worker):
        self.registry.unregister(worker)

    def heartbeat(self, worker, now):
        self.registry.heartbeat(worker, now)

    def reap(self, now):
        lost, orphans = self.registry.take_lost(now)
        for job_id in orphans:
            self.queues.requeue(job_id, now)
        return lost

    def settle(self, now):
        return self.ledger.settle(now)

    def compact(self):
        return self.ledger.compact()

    def pending(self, queue):
        return self.queues.pending(queue)

    def job(self, job_id):
        return self.queues.get(job_id)

    def worker_jobs(self, worker):
        return self.registry.jobs_of(worker)

    def entries(self):
        return self.ledger.rows()
