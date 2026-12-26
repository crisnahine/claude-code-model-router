"""Rate limits by plan (docs/rate-limits.md). The numbers in brackets are its sections.

A bucket counts in 60,000ths of a token, so that what it gains in a millisecond is a whole number: its rate."""
from dataclasses import dataclass
from typing import Optional

from causeway import clock
from causeway.errors import GatewayError

TOKEN = clock.MINUTE


@dataclass(frozen=True)
class Numbers:
    key_rate: int
    key_burst: int
    pool_rate: int
    pool_burst: int
    a_day: Optional[int]


PLANS = {
    "trial": Numbers(40, 10, 40, 10, 200),
    "starter": Numbers(130, 30, 350, 70, 5000),
    "business": Numbers(700, 90, 1800, 240, None),
    "scale": Numbers(2300, 250, 7000, 800, None),
}
PLANS["basic"] = PLANS["starter"]
# What single customers have agreed (2.2)
AGREED = {
    "cust_harbourline": {"pool_rate": 3000, "pool_burst": 700},
    "cust_oxbow": {"key_rate": 260, "key_burst": 45},
    "cust_fernside": {"pool_rate": 9000, "pool_burst": 500},
    "cust_quillfen": {"key_rate": 600, "key_burst": 60},
    "cust_tansybank": {"a_day": 60},
}
COSTS = {"tiles": 1, "account": 1, "search": 2, "terrain": 3, "routing": 5, "matrix": 10, "export": 20}
ADDRESSES_FOR_ONE = 10
# The last day in UTC on which a key is exempt (4.1)
EXEMPT_KEYS = {"key_ox_migrate": "2027-03-31", "key_hb_probe": "2026-12-31", "key_cv_import": "2027-06-30"}


def cost_of(route, request, cached):
    """What a request costs in tokens (3)."""
    if cached:
        return 1
    if route.group == "batch":
        try:
            body = request.json()
        except (ValueError, RecursionError):
            return 1
        addresses = body.get("addresses") if isinstance(body, dict) else None
        return max(1, -(-len(addresses) // ADDRESSES_FOR_ONE)) if isinstance(addresses, list) else 1
    if route.group == "export" and request.method != "POST":
        return 1
    return COSTS[route.group]


class Bucket:
    def __init__(self, scope, rate, burst):
        self.scope, self.rate, self.burst = scope, rate, burst
        self.level, self.at = burst * TOKEN, None

    def level_at(self, now):
        return self.level if self.at is None else min(self.burst * TOKEN, self.level + (now - self.at) * self.rate)

    def share(self, cost):
        """What a cost means for this bucket: the burst at most (1.5)."""
        return min(cost, self.burst) * TOKEN

    def wait(self, cost, now):
        """Milliseconds until the cost is there, rounded up."""
        return max(0, -((self.level_at(now) - self.share(cost)) // self.rate))

    def add(self, amount, now):
        self.level, self.at = min(self.burst * TOKEN, self.level_at(now) + amount), now

    def show(self, now):
        level = self.level_at(now)
        return {"limit": self.burst, "remaining": level // TOKEN,
                "reset": seconds(-((level - self.burst * TOKEN) // self.rate))}


def seconds(milliseconds):
    return -(-milliseconds // clock.SECOND)


class Charge:
    """What one request took, so that it can be given back (4.3)."""

    def __init__(self, limits, customer, buckets, cost, now):
        self.limits, self.customer, self.buckets, self.cost, self.now = limits, customer, buckets, cost, now

    def take(self):
        self.book(-1)

    def give_back(self):
        self.book(1)

    def book(self, sign):
        for bucket in self.buckets:
            bucket.add(sign * bucket.share(self.cost), self.now)
        self.limits.count(self.customer, self.now, -sign)

    def headers(self):
        """About the bucket with less in it, the key's if they are the same (5.3)."""
        scope, shown = min(((bucket.scope, bucket.show(self.now)) for bucket in self.buckets),
                           key=lambda pair: pair[1]["remaining"])
        return {"RateLimit-Scope": scope, "RateLimit-Limit": str(shown["limit"]),
                "RateLimit-Remaining": str(shown["remaining"]), "RateLimit-Reset": str(shown["reset"])}


class Limits:
    def __init__(self, customers):
        self.customers = customers
        self.buckets = {}
        self.days = {}
        self.first_keys = {}
        for customer in customers.values():
            replaces = {key.id: key.replaces for key in customer.keys}
            for key in replaces:
                first = key
                while replaces[first] is not None:
                    first = replaces[first]
                self.first_keys[key] = first

    @staticmethod
    def numbers(customer):
        plan = PLANS[customer.plan]
        return Numbers(**{**vars(plan), **AGREED.get(customer.id, {})})

    def key_bucket(self, customer, key):
        name = ("key", self.first_keys[key.id])
        if name not in self.buckets:
            numbers = self.numbers(customer)
            self.buckets[name] = Bucket("key", numbers.key_rate, numbers.key_burst)
        return self.buckets[name]

    def pool(self, customer):
        if customer.organisation is None:
            name, members = ("customer", customer.id), [customer]
        else:
            name = ("organisation", customer.organisation)
            members = [c for c in self.customers.values() if c.organisation == customer.organisation
                       and c.status != "suspended" and c.plan != "internal"]
        if name not in self.buckets:
            numbers = [self.numbers(member) for member in members or [customer]]
            self.buckets[name] = Bucket("pool", max(n.pool_rate for n in numbers), max(n.pool_burst for n in numbers))
        return self.buckets[name]

    def used(self, customer, now):
        """Requests that went through on the day of `now`."""
        day, used = self.days.get(customer.id, (None, 0))
        return used if day == now // clock.DAY else 0

    def count(self, customer, now, requests):
        self.days[customer.id] = (now // clock.DAY, self.used(customer, now) + requests)

    @staticmethod
    def exempt(key, now):
        return clock.day(now) <= EXEMPT_KEYS.get(key.id, "")

    def charge(self, customer, key, route, request, cached, now):
        """Take what a request costs. None for an exempt request; a refused one raises GatewayError with 429."""
        if route.group == "status" or customer.plan == "internal" or self.exempt(key, now):
            return None
        buckets = [self.key_bucket(customer, key), self.pool(customer)]
        charge = Charge(self, customer, buckets, cost_of(route, request, cached), now)
        a_day = self.numbers(customer).a_day
        used_up = a_day is not None and self.used(customer, now) >= a_day
        wait = max(bucket.wait(charge.cost, now) for bucket in buckets)
        if used_up:
            wait = max(wait, clock.DAY - now % clock.DAY)
        if wait:
            headers = {"Retry-After": str(seconds(wait)), **charge.headers()}
            if used_up:
                raise GatewayError(429, "quota_exhausted", f"All {a_day} requests of the day are used up.", headers)
            raise GatewayError(429, "rate_limited", "Too many requests. Please wait a moment.", headers)
        charge.take()
        return charge

    def report(self, customer, now):
        """What the support desk sees (6)."""
        if customer.plan == "internal":
            return None
        a_day = self.numbers(customer).a_day
        return {"pool": self.pool(customer).show(now),
                "keys": {key.id: None if self.exempt(key, now) else self.key_bucket(customer, key).show(now)
                         for key in customer.keys},
                "day": None if a_day is None else {"limit": a_day, "used": self.used(customer, now)}}
