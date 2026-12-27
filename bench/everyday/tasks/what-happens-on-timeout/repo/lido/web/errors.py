"""From an exception to what the client is told."""
from lido.errors import (Conflict, InvalidRequest, LidoError, NotAllowed, NotFound, PaymentDeclined, PaymentError,
                         PaymentUncertain, ProviderError, ProviderTimeout, SoldOut)
from lido.web.router import Response

DEFAULTS = {
    InvalidRequest: (422, "error.invalid"),
    NotAllowed: (403, "error.not_allowed"),
    NotFound: (404, "error.not_found"),
    Conflict: (409, "error.conflict"),
    SoldOut: (409, "error.sold_out"),
    PaymentDeclined: (402, "payment.declined"),
    PaymentUncertain: (503, "payment.unconfirmed"),
    PaymentError: (502, "payment.failed"),
    ProviderTimeout: (504, "payment.provider_slow"),
    ProviderError: (502, "payment.provider_trouble"),
    LidoError: (500, "error.internal"),
}
RETRY_AFTER = {502: "30", 504: "60"}


def describe(exc: Exception, overrides: dict) -> tuple:
    """The status and the message key for an exception.

    The class of the exception is looked up first, then its parents, from the nearest to the farthest. For each class the
    route's own entry comes before the general one."""
    for cls in type(exc).__mro__:
        for table in (overrides, DEFAULTS):
            if cls in table:
                return table[cls]
    return DEFAULTS[LidoError]


def answer_for(exc: Exception, overrides: dict) -> Response:
    status, key = describe(exc, overrides)
    headers = {"Retry-After": RETRY_AFTER[status]} if status in RETRY_AFTER else {}
    return Response(status, key, headers=headers)
