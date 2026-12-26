"""The exceptions that a service may raise. lido/web/errors.py says what a client is told about each."""


class LidoError(Exception):
    """The root of them all. `detail` goes to the log, never to a client."""

    def __init__(self, detail=""):
        super().__init__(detail)
        self.detail = detail


class NotFound(LidoError):
    """There is no such thing, or it belongs to somebody else."""


class InvalidRequest(LidoError):
    """The body lacks something, or has a value that we can't use."""


class NotAllowed(LidoError):
    """The caller isn't signed in."""


class Conflict(LidoError):
    """What is asked for doesn't fit the state that the thing is in."""


class SoldOut(Conflict):
    """No place is left."""


class PaymentError(LidoError):
    """We don't have the money. `payment_id` is the row in `payments`."""

    def __init__(self, detail="", payment_id=None):
        super().__init__(detail)
        self.payment_id = payment_id


class PaymentDeclined(PaymentError):
    """The bank said no."""


class PaymentUncertain(PaymentError):
    """We can't say whether the money was taken."""


class ProviderError(LidoError):
    """Something went wrong between us and a payment provider. `provider` is its name."""

    def __init__(self, provider, detail=""):
        super().__init__(f"{provider}: {detail}")
        self.provider = provider


class ProviderTimeout(ProviderError):
    """The provider was too slow."""


class ConnectTimeout(ProviderTimeout):
    """There was no connection, so the provider hasn't got the request."""


class ReadTimeout(ProviderTimeout):
    """The request went out, and no answer came."""


class ProviderFault(ProviderError):
    """The provider answered with a 5xx."""


class ProviderRefusal(ProviderError):
    """The provider answered with a 4xx. `code` is the reason it gave."""

    def __init__(self, provider, code):
        super().__init__(provider, code)
        self.code = code
