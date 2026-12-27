"""Paywick, our payment provider. docs/payment-provider.md has their contract."""
import hashlib
import hmac
import json
import socket
import urllib.error
import urllib.request

from shop import config


class GatewayTimeout(Exception):
    """No answer in time. Paywick may have taken the call or not."""


class GatewayDeclined(Exception):
    """Paywick said no. Nothing was moved."""


class PaywickGateway:
    def __init__(self, url=config.PAYWICK_URL, key=config.PAYWICK_KEY, timeout=config.PAYWICK_TIMEOUT_SECONDS):
        self.url, self.key, self.timeout = url, key, timeout

    def create_refund(self, charge, amount, currency, reference, idempotency_key):
        """Asks for a refund on a charge. Returns when Paywick has taken it; an event tells how it ends."""
        body = {"charge": charge, "amount": amount, "currency": currency, "reference": reference}
        request = urllib.request.Request(
            f"{self.url}/v2/refunds",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
                "Idempotency-Key": idempotency_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout):
                return
        except urllib.error.HTTPError as error:
            if error.code == 402:
                raise GatewayDeclined(error.read().decode("utf-8", "replace")[:200]) from None
            raise
        except (socket.timeout, urllib.error.URLError) as error:
            if isinstance(getattr(error, "reason", error), socket.timeout):
                raise GatewayTimeout(str(error)) from None
            raise


def sign(body, secret):
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def verify(body, signature, secret):
    """Whether the bytes of an event were signed with our secret."""
    return hmac.compare_digest(sign(body, secret), signature or "")
