"""What a hire costs. Whole cents, and whole days: the first and the last day both count."""


def days_of(starts_on, ends_on):
    if ends_on < starts_on:
        raise ValueError("a hire can't end before it starts")
    return (ends_on - starts_on).days + 1


def billable_days(days):
    """The seventh day of each full week is free."""
    return days - days // 7


def line_total(daily_rate_cents, starts_on, ends_on):
    return daily_rate_cents * billable_days(days_of(starts_on, ends_on))


def damage_waiver(total_cents, percent=12):
    """Rounded half up, since that is what the printed price list does."""
    return (total_cents * percent + 50) // 100


def quote(lines, starts_on, ends_on, waiver=True):
    """lines: (description, daily rate in cents). Returns the lines of the quote and its total."""
    out = [(text, line_total(rate, starts_on, ends_on)) for text, rate in lines]
    if waiver:
        out.append(("Damage waiver", damage_waiver(sum(cents for _, cents in out))))
    return out, sum(cents for _, cents in out)
