"""What a customer record looks like. docs/customer-record.md says what each field holds."""

FIELDS = ("ref", "name", "type", "street", "postcode", "city", "country", "email", "phone", "vat_id", "currency",
          "credit_limit", "payment_days", "invoice_by", "customer_since", "closed_on", "parent_ref", "updated_on")
NUMBERS = ("credit_limit", "payment_days")
TYPES = ("company", "person")


def check_shape(record):
    """Refuse a record that hasn't exactly the fields it should have, or a number where text belongs. Whether what is
    in the fields makes sense is for whoever fills them."""
    if tuple(record) != FIELDS:
        raise ValueError(f"a customer record has the fields {', '.join(FIELDS)}, in this order")
    for field, value in record.items():
        wanted = int if field in NUMBERS else str
        if type(value) is not wanted:
            raise ValueError(f"{field} must be {'a whole number' if wanted is int else 'text'}, not {value!r}")
    return record


def is_closed(record, today):
    return bool(record["closed_on"]) and record["closed_on"] <= today.isoformat()
