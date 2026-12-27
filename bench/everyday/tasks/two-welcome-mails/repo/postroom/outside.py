"""The real clock and the real network. Tests bring their own (docs/architecture.md)."""
import http.client
import time
import urllib.error
import urllib.request


class SystemClock:
    def now(self) -> float:
        return time.time()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


class HttpTransport:
    def __init__(self, base_url: str, token: str, timeout: float = 30):
        self.base_url, self.token, self.timeout = base_url.rstrip("/"), token, timeout

    def __call__(self, method: str, path: str, headers: dict, body: bytes):
        request = urllib.request.Request(self.base_url + path, data=body or None, method=method,
                                         headers={**headers, "Authorization": f"Bearer {self.token}"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as answer:
                return answer.status, {k.lower(): v for k, v in answer.headers.items()}, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, {k.lower(): v for k, v in error.headers.items()}, error.read()
        except (OSError, http.client.HTTPException) as error:
            raise TimeoutError(f"no answer: {error}") from None
