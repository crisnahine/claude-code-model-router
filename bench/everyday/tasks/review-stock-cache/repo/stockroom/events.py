"""Tells the rest of the process what the service wrote. docs/events.md has the rules."""
import logging
import threading
from collections import defaultdict
from dataclasses import dataclass
from typing import Tuple

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class StockChanged:
    sku: str
    warehouses: Tuple[str, ...]
    reason: str
    kits: Tuple[str, ...] = ()


@dataclass(frozen=True)
class SafetyChanged:
    sku: str
    channel: str
    kits: Tuple[str, ...] = ()


@dataclass(frozen=True)
class KitDefined:
    kit: str


class EventBus:
    def __init__(self):
        self._lock = threading.Lock()
        self._handlers = defaultdict(list)

    def subscribe(self, event_type, handler):
        with self._lock:
            self._handlers[event_type].append(handler)

    def publish(self, event):
        with self._lock:
            handlers = list(self._handlers[type(event)])
        for handler in handlers:
            try:
                handler(event)
            except Exception:
                log.exception("a handler of %s failed", type(event).__name__)
