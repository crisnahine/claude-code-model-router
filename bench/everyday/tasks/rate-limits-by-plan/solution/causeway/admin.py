"""What the support desk sees of a customer."""
from collections import Counter

from causeway import clock


def key_report(key, now):
    expired = key.expires is not None and clock.day(now) > key.expires
    return {"id": key.id, "scopes": sorted(key.scopes), "status": "expired" if expired and key.status == "active" else key.status,
            "expires": key.expires, "replaces": key.replaces}


def customer_report(gateway, customer_id, now):
    """A customer as a dict that can be printed as JSON. Raises KeyError for one that isn't in the config."""
    customer = gateway.config.customers[customer_id]
    lines = gateway.log.of_customer(customer_id)
    return {
        "id": customer.id,
        "name": customer.name,
        "plan": customer.plan,
        "status": customer.status,
        "organisation": customer.organisation,
        "keys": [key_report(key, now) for key in customer.keys],
        "recent": {"requests": len(lines), "by_status": {str(s): n for s, n in sorted(Counter(l["status"] for l in lines).items())},
                   "last": lines[-1]["at"] if lines else None},
        "limits": gateway.limits.report(customer, now),
    }
