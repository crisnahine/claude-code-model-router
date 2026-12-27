"""Get an object from an upstream index: time limits, further tries and redirects."""
import http.client
import random
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

# With the waits doubling, one more try would come after most clients have given up.
MOST_RETRIES = 8
RETRIED = {408, 425, 429, 500, 502, 503, 504}


class FetchError(Exception):
    """No answer from the upstream after the last try."""


def check(settings):
    """The faults of settings that don't go together, or that this module can't work with."""
    faults = []
    if settings["fetch.timeout"] > settings["server.request_timeout"]:
        faults.append("fetch.timeout is more than server.request_timeout, so a client would be cut off first")
    if settings["fetch.retries"] > MOST_RETRIES:
        faults.append(f"fetch.retries is more than {MOST_RETRIES}")
    return faults


def waits(settings, chance=random.random):
    """The pause before each further try, in milliseconds: doubled each time, with up to a quarter added by chance so
    that many clients don't come back at once."""
    pause = settings["fetch.backoff"]
    for _ in range(settings["fetch.retries"]):
        yield int(pause * (1 + chance() / 4))
        pause *= 2


class Redirects(urllib.request.HTTPRedirectHandler):
    def __init__(self, most):
        self.max_redirections = most
        self.max_repeats = min(most, 4)


def quick(base, limit):
    """A connection class that gives up sooner while it connects than while it reads."""
    class Quick(base):
        def connect(self):
            whole, self.timeout = self.timeout, limit
            super().connect()
            self.sock.settimeout(whole)
    return Quick


class Plain(urllib.request.HTTPHandler):
    def __init__(self, limit):
        super().__init__()
        self.limit = limit

    def http_open(self, request):
        return self.do_open(quick(http.client.HTTPConnection, self.limit), request)


class Secure(urllib.request.HTTPSHandler):
    def __init__(self, limit, context):
        super().__init__(context=context)
        self.limit, self.context = limit, context

    def https_open(self, request):
        return self.do_open(quick(http.client.HTTPSConnection, self.limit), request, context=self.context)


class Pool:
    """Lets a fixed number of requests at the upstreams go on at one time. The others wait their turn."""

    def __init__(self, size):
        self.slots = threading.BoundedSemaphore(size)

    def __enter__(self):
        self.slots.acquire()

    def __exit__(self, *error):
        self.slots.release()


def opener(settings):
    """What opens URLs under the present settings."""
    context = ssl.create_default_context()
    if not settings["fetch.verify_tls"]:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    proxy = settings["fetch.proxy"]
    limit = settings["fetch.connect_timeout"] / 1000
    handlers = [Redirects(settings["fetch.max_redirects"]), Plain(limit), Secure(limit, context),
                urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {})]
    made = urllib.request.build_opener(*handlers)
    made.addheaders = [("User-Agent", settings["fetch.user_agent"])]
    return made


def once(settings, url):
    """(status, body) of one try. A status that says "not there" is an answer too."""
    if random.randrange(100) < settings["fetch.fault_rate"]:
        raise FetchError("a fault made up for a test")
    try:
        with opener(settings).open(url, timeout=settings["fetch.timeout"] / 1000) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, b""


def fetch(settings, url, once=once, sleep=time.sleep):
    """(status, body) from the upstream, after as many tries as the settings allow."""
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        raise FetchError(f"not a web address: {url}")
    pauses = waits(settings)
    while True:
        try:
            status, body = once(settings, url)
            if status not in RETRIED:
                return status, body
            fault = f"status {status}"
        except (OSError, FetchError) as error:
            fault = str(error)
        pause = next(pauses, None)
        if pause is None:
            raise FetchError(f"{url}: {fault}")
        sleep(pause / 1000)
