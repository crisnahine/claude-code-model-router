"""Sends the deliveries, one request at a time (docs/webhooks.md, section 2)."""
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime

from stallbook.clock import to_text
from stallbook.net import TransportError
from stallbook.webhooks.signing import headers

WAITS = (timedelta(seconds=30), timedelta(minutes=2), timedelta(minutes=10), timedelta(hours=1), timedelta(hours=6))
MOST_TRIES = len(WAITS) + 1
LONGEST_WAIT = timedelta(hours=12)


def try_again(status):
    return status is None or status in (408, 425, 429) or 500 <= status <= 599


def asked_wait(answer, now):
    """How long the Retry-After header asks us to wait, or no time at all where it doesn't count."""
    nothing = timedelta(0)
    if answer is None or answer.status not in (429, 503):
        return nothing
    text = answer.headers.get("retry-after", "").strip()
    if text.isascii() and text.isdigit():
        return timedelta(seconds=min(int(text), int(LONGEST_WAIT.total_seconds())))
    try:
        moment = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return nothing
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return min(moment - now, LONGEST_WAIT)


class Webhooks:
    def __init__(self, deliveries, endpoints, clock, transport, config):
        self.deliveries = deliveries
        self.endpoints = endpoints
        self.clock = clock
        self.transport = transport
        self.config = config

    def run(self):
        """Make the deliveries of new events, then send until nothing can go. Each outcome is committed before the next
        request, and no transaction is open during one. Returns the number of requests."""
        self.deliveries.make()
        sent = 0
        while True:
            delivery = self.deliveries.next_to_send()
            if delivery is None:
                return sent
            self._send(delivery)
            sent += 1

    def _send(self, delivery):
        endpoint = self.endpoints.get(delivery["endpoint_id"])
        started = self.clock.now()
        try:
            answer = self.transport.post(
                endpoint["url"], headers=headers(delivery, endpoint, int(started.timestamp()), to_text(started)),
                body=delivery["body"], timeout=self.config.webhook_timeout_seconds)
        except TransportError:
            answer = None
        self._settle(delivery, to_text(started), answer)

    def _settle(self, delivery, when, answer):
        status = answer.status if answer else None
        if status is not None and 200 <= status <= 299:
            self.deliveries.delivered(delivery, when, status)
        elif status == 410:
            self.deliveries.gone(delivery, when, status)
        elif not try_again(status):
            self.deliveries.died(delivery, when, status, "rejected")
        elif delivery["tries"] + 1 >= MOST_TRIES:
            self.deliveries.died(delivery, when, status, "exhausted")
        else:
            now = self.clock.now()
            wait = max(WAITS[delivery["tries"]], asked_wait(answer, now))
            self.deliveries.failed(delivery, when, status, to_text(now + wait))
