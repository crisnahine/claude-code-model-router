"""httpkit 2: a small HTTP client for the internal APIs."""
from .client import Client, Page, Reply, Request
from .errors import (ConnectError, HttpStatusError, HttpkitError, NotFoundError, RequestTimeout,
                     ServerError)

__version__ = "2.0.0"
__all__ = ["Client", "Page", "Reply", "Request", "HttpkitError", "ConnectError", "RequestTimeout", "HttpStatusError",
           "NotFoundError", "ServerError"]
