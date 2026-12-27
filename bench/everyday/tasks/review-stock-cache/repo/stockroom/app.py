"""Builds the objects of one process and connects them."""
from dataclasses import dataclass
from typing import Any, Optional

from stockroom.admin import StockPage
from stockroom.api import Api
from stockroom.cache import CachedStockReader, CacheInvalidator, LevelStore
from stockroom.checkout import Checkout
from stockroom.clock import Clock
from stockroom.events import EventBus
from stockroom.replenishment import ReorderWatcher
from stockroom.repository import Repository
from stockroom.service import StockService


@dataclass
class App:
    settings: Any
    clock: Any
    repository: Repository
    bus: EventBus
    service: StockService
    levels: Any  # what every reader gets: the cached reader, or the service itself when the cache is off
    store: Optional[LevelStore]
    checkout: Checkout
    watcher: ReorderWatcher
    page: StockPage
    api: Api


def build(settings, clock=None):
    clock = clock or Clock()
    repository = Repository(settings.database)
    repository.create_schema()
    bus = EventBus()
    service = StockService(repository, bus, settings, clock)
    store = None
    levels = service
    if settings.cache_enabled:
        store = LevelStore(settings.cache_ttl_seconds, settings.cache_stale_seconds, settings.cache_max_entries, clock.ticks)
        levels = CachedStockReader(service, store)
        # First, since the handlers after it read levels.
        CacheInvalidator(store, settings.warehouses).attach(bus)
    watcher = ReorderWatcher(levels, repository)
    watcher.attach(bus)
    checkout = Checkout(levels, service, settings)
    page = StockPage(levels, service, repository, settings)
    return App(settings, clock, repository, bus, service, levels, store, checkout, watcher, page,
               Api(levels, checkout, store))
