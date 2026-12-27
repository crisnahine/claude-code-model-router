"""The charges for jobs: labels, wrapping, repacking and the other services that a customer can order."""
from .. import dates


def services(store):
    return {row["id"]: row for row in store.scan("services", "id")}


def charges(store, month, prices):
    return [charge(job, prices) for job in store.scan("jobs", "day", *dates.bounds(month))]


def charge(job, prices):
    service = prices[job["service"]]
    pence = max(job["quantity"] * service["pence"], service["minimum"])
    return {"id": job["id"], "customer": job["customer"], "site": job["site"], "day": job["day"], "pence": pence}
