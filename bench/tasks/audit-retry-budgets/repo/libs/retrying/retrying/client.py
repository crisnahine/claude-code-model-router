"""The base of every client of another service."""
import time
from dataclasses import replace

from .errors import TransientError, UpstreamUnavailable
from .policy import RetryPolicy
from .transport import Transport


class Client:
    """Settings come from `clients.<name>` in the service's merged settings: the keys at that level apply to every
    operation, and `operations.<operation>` under it sets keys for one operation."""

    name = ""

    def __init__(self, ctx):
        self.ctx = ctx
        self.log = ctx.logger(f"client.{self.name}")
        self.settings = ctx.settings.get("clients", {}).get(self.name, {})
        self.transport = Transport(self.settings.get("base_url", f"http://{self.name}.internal"),
                                   pool_size=self.settings.get("pool_size", 4))

    def policy(self, operation):
        client_layer = {k: v for k, v in self.settings.items() if k != "operations"}
        operation_layer = self.settings.get("operations", {}).get(operation, {})
        return RetryPolicy().merged(client_layer).merged(operation_layer)

    def unavailable(self, operation):
        return UpstreamUnavailable(f"{self.name}.{operation}")

    def _call(self, operation, payload, attempts=None, timeout_seconds=None):
        policy = self.policy(operation)
        if attempts is not None:
            policy = replace(policy, attempts=attempts)
        if timeout_seconds is not None:
            policy = replace(policy, timeout_seconds=timeout_seconds)
        last = None
        for attempt in range(1, policy.attempts + 1):
            if attempt > 1:
                time.sleep(policy.backoff_before(attempt))
            try:
                return self.transport.post(operation, payload, timeout=policy.timeout_seconds)
            except TransientError as exc:
                self.log.info("%s.%s attempt %d of %d failed: %s", self.name, operation, attempt, policy.attempts, exc)
                last = exc
        raise self.unavailable(operation) from last
