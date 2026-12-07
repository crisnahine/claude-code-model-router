"""Fields that inventory events share."""


def record_keys(record):
    """The fields that name an item in a log event."""
    return {"sku": record["sku"]}
