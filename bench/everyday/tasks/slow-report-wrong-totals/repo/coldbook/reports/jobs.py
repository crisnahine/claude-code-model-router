"""The charges for jobs: labels, wrapping, repacking and the other services that a customer can order."""
from .. import dates


def charges(store, month):
    first, last = dates.bounds(month)
    return [charge(store, job) for job in store.scan("jobs", "day", first, last)]


def charge(store, job):
    service = store.read("services", job["service"])
    pence = max(job["quantity"] * service["pence"], service["minimum"])
    return {"id": job["id"], "customer": job["customer"], "site": job["site"], "day": job["day"], "pence": pence}
