"""The weather service, by HTTP."""
import json
import urllib.error
import urllib.request

from tideway.errors import ServiceError


class Service:
    def __init__(self, url, key, wait=60, fetch=urllib.request.urlopen):
        self._url, self._key, self._wait, self._fetch = url, key, wait, fetch

    def send(self, body):
        request = urllib.request.Request(self._url, json.dumps(body).encode(), {"Content-Type": "application/json", "X-Station-Key": self._key})
        try:
            with self._fetch(request, timeout=self._wait) as answer:
                if answer.status != 202:
                    raise ServiceError(f"the service answered with {answer.status}")
        except urllib.error.HTTPError as error:
            raise ServiceError(f"the service answered with {error.code}") from None
        except OSError as error:
            raise ServiceError(f"the service can't be reached: {error}") from None
