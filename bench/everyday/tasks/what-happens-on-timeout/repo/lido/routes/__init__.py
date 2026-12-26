"""The routes. Importing a module here registers what it has."""
from lido.errors import InvalidRequest, NotAllowed
from lido.web.router import Request


def customer_of(request: Request) -> int:
    if not request.customer:
        raise NotAllowed("nobody is signed in")
    return request.customer


def field(request: Request, name: str, kind=str, default=None):
    """A field of the body. Without a default it has to be there."""
    value = request.body.get(name, default)
    if value is None or not isinstance(value, kind) or isinstance(value, bool):
        raise InvalidRequest(f"{name} is {value!r}")
    return value


from lido.routes import courses, gift_cards, memberships, orders  # noqa: E402,F401
