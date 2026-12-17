"""Splitting amounts in cents."""


def split(total, parts):
    return [total // parts] * parts


def split_even(total, parts):
    base, extra = divmod(total, parts)
    return [base + (1 if i < extra else 0) for i in range(parts)]
