"""The rules on stock. docs/stock-service.md is the contract, docs/kits.md has the rules for kits."""
from collections import Counter

from stockroom.errors import InvalidChange, NotEnoughStock, UnknownChannel, UnknownSku, UnknownWarehouse
from stockroom.events import KitDefined, SafetyChanged, StockChanged
from stockroom.models import CHANNELS, NETWORK, StockLevel


class StockService:
    def __init__(self, repository, bus, settings, clock):
        self._repository = repository
        self._bus = bus
        self._settings = settings
        self._clock = clock

    # Reading. `fresh` is there for the cached reader, which has the same calls. What comes from here is always fresh.

    def get_level(self, sku, warehouse, channel, fresh=False):
        self._check_place(warehouse, channel)
        with self._repository.snapshot() as view:
            return self._level(view, sku, warehouse, channel)

    def get_levels(self, skus, warehouse, channel, fresh=False):
        self._check_place(warehouse, channel)
        with self._repository.snapshot() as view:
            return [self._level(view, sku, warehouse, channel) for sku in skus]

    def get_network_level(self, sku, channel, fresh=False):
        self._check_channel(channel)
        with self._repository.snapshot() as view:
            levels = [self._level(view, sku, warehouse, channel) for warehouse in self._settings.online_warehouses]
            if not levels:
                self._known(view, sku)
            return StockLevel(sku, NETWORK, channel,
                              on_hand=sum(level.on_hand for level in levels),
                              reserved=sum(level.reserved for level in levels),
                              available=sum(level.available for level in levels))

    # Writing. Each method is one transaction, and tells the bus what it changed.

    def receive(self, sku, warehouse, quantity, reference):
        self._check_warehouse(warehouse)
        if quantity < 1:
            raise InvalidChange(f"a delivery of {quantity} pieces")
        with self._repository.transaction() as tx:
            self._countable(tx, sku)
            tx.add_on_hand(sku, warehouse, quantity)
            tx.log_movement(self._clock.now(), sku, warehouse, quantity, f"received {reference}")
            kits = tx.kits_with(sku)
        self._bus.publish(StockChanged(sku, (warehouse,), "received", kits))

    def adjust(self, sku, warehouse, delta, reason):
        self._check_warehouse(warehouse)
        if delta == 0:
            raise InvalidChange("a correction of 0 pieces")
        with self._repository.transaction() as tx:
            self._countable(tx, sku)
            on_hand, reserved = tx.counts(sku, warehouse)
            if on_hand + delta < reserved:
                raise InvalidChange(f"{sku} in {warehouse} would fall to {on_hand + delta}, with {reserved} reserved")
            tx.add_on_hand(sku, warehouse, delta)
            tx.log_movement(self._clock.now(), sku, warehouse, delta, f"adjusted: {reason}")
            kits = tx.kits_with(sku)
        self._bus.publish(StockChanged(sku, (warehouse,), "adjusted", kits))

    def reserve_order(self, order, warehouse, channel, lines):
        """Reserves every line in this warehouse, or nothing. A kit reserves its parts."""
        self._check_place(warehouse, channel)
        if not lines or any(line.quantity < 1 for line in lines):
            raise InvalidChange(f"order {order} has no lines, or a line without a quantity")
        events = []
        with self._repository.transaction() as tx:
            if tx.reservations(order):
                raise InvalidChange(f"order {order} is reserved already")
            wanted = self._pieces(tx, lines)
            short = {}
            for sku, quantity in wanted.items():
                available = self._item_level(tx, sku, warehouse, channel).available
                if available < quantity:
                    short[sku] = available
            if short:
                raise NotEnoughStock(short)
            for sku, quantity in wanted.items():
                tx.add_reserved(sku, warehouse, quantity)
                tx.add_reservation(order, sku, warehouse, quantity)
                events.append(StockChanged(sku, (warehouse,), "reserved", tx.kits_with(sku)))
        self._publish(events)

    def release_order(self, order):
        events = []
        with self._repository.transaction() as tx:
            for sku, warehouse, quantity in self._reserved_rows(tx, order):
                tx.add_reserved(sku, warehouse, -quantity)
                events.append(StockChanged(sku, (warehouse,), "released", tx.kits_with(sku)))
            tx.delete_reservations(order)
        self._publish(events)

    def ship_order(self, order):
        events = []
        with self._repository.transaction() as tx:
            for sku, warehouse, quantity in self._reserved_rows(tx, order):
                tx.add_reserved(sku, warehouse, -quantity)
                tx.add_on_hand(sku, warehouse, -quantity)
                tx.log_movement(self._clock.now(), sku, warehouse, -quantity, f"shipped {order}")
                events.append(StockChanged(sku, (warehouse,), "shipped", tx.kits_with(sku)))
            tx.delete_reservations(order)
        self._publish(events)

    def transfer(self, sku, source, target, quantity):
        self._check_warehouse(source)
        self._check_warehouse(target)
        if quantity < 1 or source == target:
            raise InvalidChange(f"a transfer of {quantity} pieces from {source} to {target}")
        with self._repository.transaction() as tx:
            self._countable(tx, sku)
            on_hand, reserved = tx.counts(sku, source)
            if on_hand - reserved < quantity:
                raise NotEnoughStock({sku: max(0, on_hand - reserved)})
            now = self._clock.now()
            tx.add_on_hand(sku, source, -quantity)
            tx.log_movement(now, sku, source, -quantity, f"moved to {target}")
            tx.add_on_hand(sku, target, quantity)
            tx.log_movement(now, sku, target, quantity, f"moved from {source}")
            self._bus.publish(StockChanged(sku, (source, target), "transferred", tx.kits_with(sku)))

    def set_safety(self, sku, channel, quantity):
        self._check_channel(channel)
        if quantity < 0:
            raise InvalidChange(f"a safety stock of {quantity}")
        with self._repository.transaction() as tx:
            self._countable(tx, sku)
            tx.set_safety(sku, channel, quantity)
            kits = tx.kits_with(sku)
        self._bus.publish(SafetyChanged(sku, channel, kits))

    def define_kit(self, kit, parts):
        """`parts` maps the SKU of each part to how many of it the kit takes."""
        if not parts or any(quantity < 1 for quantity in parts.values()):
            raise InvalidChange(f"kit {kit} has no parts, or a part without a quantity")
        with self._repository.transaction() as tx:
            if self._known(tx, kit).kind != "kit":
                raise InvalidChange(f"{kit} is not a kit in the catalogue")
            for part in parts:
                self._countable(tx, part)
            tx.replace_parts(kit, sorted(parts.items()))
        self._bus.publish(KitDefined(kit))

    # What both sides share.

    def _publish(self, events):
        for event in events:
            self._bus.publish(event)

    def _check_place(self, warehouse, channel):
        self._check_warehouse(warehouse)
        self._check_channel(channel)

    def _check_warehouse(self, warehouse):
        if warehouse not in self._settings.warehouses:
            raise UnknownWarehouse(warehouse)

    def _check_channel(self, channel):
        if channel not in CHANNELS:
            raise UnknownChannel(channel)

    def _known(self, view, sku):
        item = view.item(sku)
        if item is None:
            raise UnknownSku(sku)
        return item

    def _countable(self, view, sku):
        if self._known(view, sku).kind == "kit":
            raise InvalidChange(f"{sku} is a kit, only its parts are counted")

    def _reserved_rows(self, tx, order):
        rows = tx.reservations(order)
        if not rows:
            raise InvalidChange(f"order {order} has no reservation")
        return rows

    def _pieces(self, view, lines):
        """What the lines take out of the shelves: item SKU to quantity, with each kit taken apart."""
        pieces = Counter()
        for line in lines:
            if self._known(view, line.sku).kind == "kit":
                parts = view.parts_of(line.sku)
                if not parts:
                    raise NotEnoughStock({line.sku: 0})
                for part, quantity in parts:
                    pieces[part] += quantity * line.quantity
            else:
                pieces[line.sku] += line.quantity
        return pieces

    def _level(self, view, sku, warehouse, channel):
        if self._known(view, sku).kind == "kit":
            return self._kit_level(view, sku, warehouse, channel)
        return self._item_level(view, sku, warehouse, channel)

    def _item_level(self, view, sku, warehouse, channel):
        on_hand, reserved = view.counts(sku, warehouse)
        available = max(0, on_hand - reserved - view.safety(sku, channel))
        return StockLevel(sku, warehouse, channel, on_hand, reserved, available)

    def _kit_level(self, view, kit, warehouse, channel):
        parts = [(self._item_level(view, part, warehouse, channel), quantity) for part, quantity in view.parts_of(kit)]
        return StockLevel(kit, warehouse, channel,
                          on_hand=min((level.on_hand // quantity for level, quantity in parts), default=0),
                          reserved=0,
                          available=min((level.available // quantity for level, quantity in parts), default=0))
