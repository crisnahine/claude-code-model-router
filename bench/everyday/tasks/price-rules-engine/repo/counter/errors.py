"""Errors that the order desk raises."""


class CounterError(Exception):
    """Anything that the order desk can't do, with a message for the person at the till."""


class OrderError(CounterError):
    """An order that can't be priced as it stands."""


class StockError(CounterError):
    """A stock file or a booking that doesn't add up."""
