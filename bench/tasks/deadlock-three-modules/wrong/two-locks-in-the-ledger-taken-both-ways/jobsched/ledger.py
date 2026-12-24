"""What each job costs. A job's entry is opened when a worker claims it, priced when it completes and voided if it dies.

A job that ran more than once is priced again by `settle` at the rate its worker has now. One lock covers the ledger.
"""
import contextlib

from .locks import new_lock

HELD, CHARGED, VOID = "held", "charged", "void"


class Ledger:
    def __init__(self):
        self.lock = new_lock()  # the entries
        self.money = new_lock()  # the accounts
        self.entries = {}
        self.accounts = {}
        self.queues = None
        self.registry = None

    def attach(self, queues, registry):
        self.queues, self.registry = queues, registry

    @contextlib.contextmanager
    def hold(self):
        """The ledger with its lock held, for a caller that must read several entries as one."""
        with self.lock:
            yield self

    def open_account(self, worker):
        with self.money:
            self.accounts[worker] = {"open": True, "balance": 0}

    def close_account(self, worker):
        with self.money:
            account = self.accounts.setdefault(worker, {"open": True, "balance": 0})
            with self.lock:  # a job still running keeps its worker's account open
                account["open"] = any(e["worker"] == worker and e["state"] == HELD for e in self.entries.values())
            return account["balance"]

    def balance(self, worker):
        with self.money:
            return self.accounts.get(worker, {}).get("balance", 0)

    def open_entry(self, job_id, worker, rate, units):
        with self.lock:
            old = self.entries.get(job_id)
            self.entries[job_id] = {"job": job_id, "worker": worker, "rate": rate, "units": units, "state": HELD,
                                    "retried": bool(old and old["retried"]), "repriced": False, "amount": 0}

    def charge(self, job_id, worker, rate):
        with self.lock:
            entry = self.entries[job_id]
            entry["state"], entry["worker"], entry["rate"] = CHARGED, worker, rate
            entry["amount"] = entry["units"] * rate
            with self.money:
                account = self.accounts.setdefault(worker, {"open": True, "balance": 0})
                account["balance"] += entry["amount"]

    def mark_retry(self, job_id):
        with self.lock:
            entry = self.entries.get(job_id)
            if entry is not None:
                entry["retried"], entry["state"] = True, HELD

    def void(self, job_id):
        with self.lock:
            entry = self.entries.get(job_id)
            if entry is not None:
                entry["state"] = VOID

    def rows_of(self, job_id):
        with self.lock:
            return [dict(self.entries[job_id])] if job_id in self.entries else []

    def rows(self):
        with self.lock:
            return [dict(self.entries[k]) for k in sorted(self.entries)]

    def settle(self, now):
        """Price again, at its worker's current rate, each charged entry of a job that ran more than once; returns
        the total of all charged entries."""
        with self.lock:
            due = {k: e["worker"] for k, e in self.entries.items()
                   if e["state"] == CHARGED and e["retried"] and not e["repriced"]}
        rates = {worker: self.registry.rate_of(worker) for worker in set(due.values())}
        with self.lock:
            total = 0
            for key, worker in due.items():
                entry = self.entries[key]
                if entry["state"] != CHARGED or entry["repriced"] or entry["worker"] != worker:
                    continue
                old = entry["amount"]
                entry["rate"], entry["amount"], entry["repriced"] = rates[worker], entry["units"] * rates[worker], True
                with self.money:
                    account = self.accounts.setdefault(worker, {"open": True, "balance": 0})
                    account["balance"] += entry["amount"] - old
            for entry in self.entries.values():
                if entry["state"] == CHARGED:
                    total += entry["amount"]
            return total

    def compact(self):
        """Drop the entries of voided jobs and of jobs the queues report dead; returns how many went."""
        with self.lock:
            keys = list(self.entries)
        dead = {k for k in keys if self.queues.state_of(k) == "dead"}
        with self.lock:
            gone = [k for k, e in self.entries.items() if e["state"] == VOID or k in dead]
            for key in gone:
                del self.entries[key]
            return len(gone)
