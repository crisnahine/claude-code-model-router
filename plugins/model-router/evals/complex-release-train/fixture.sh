#!/bin/bash
# RELEASE_TRAIN_REFERENCE=1 also makes the seven changes, for the offline test.
set -eu

mkdir -p shop tests

cat > SPEC.md <<'MDEOF'
# Release spec

Seven changes for this release. All money is whole cents. Python standard library only.

## 1. Tax on an order (shop/tax.py)

`tax_for_lines(lines, rate_bps)` returns the tax for a list of line totals. The tax on each line is rounded to a whole cent, and the order's tax is the sum of those line taxes. `rate_bps` is in basis points, so 825 is 8.25%.

## 2. Order totals (shop/orders.py)

`order_total(lines, rate_bps, discount_cents)` takes the discount off first, then adds the tax on the discounted lines. This module needs no edit.

## 3. Stock reservations (shop/inventory.py)

A reservation holds stock until `now + ttl`. It is expired from that moment on, so at exactly `now + ttl` it no longer holds anything.

- `available(sku, now)` ignores expired reservations.
- `reserve(sku, qty, now, ttl)` raises `InsufficientStock` when `qty` is more than what is available at `now`. A failed reserve changes nothing.
- `release(reservation_id)` raises `KeyError` for an id that is not held, including one that was already released.

## 4. Rounding and splitting (shop/money.py)

- `apply_rate(cents, rate_bps)` returns `cents` times the rate, rounded half up to a whole cent. Use integers only.
- `split(total_cents, weights)` returns one part per weight, in proportion to the weights, and the parts add up to exactly `total_cents`. Cents left over after the proportional shares are handed out one at a time, starting with the earliest parts. A part with weight 0 gets nothing. Weights that are empty or add up to 0 raise `ValueError`.

## 5. Order discounts (shop/discounts.py)

`spread_discount(line_totals, discount_cents)` returns the new line totals after an order discount is spread across the lines in proportion to their totals. No line goes below zero. A discount larger than the whole order takes every line to zero, and no further. A negative discount raises `ValueError`.

## 6. Product import (shop/importer.py)

`import_products(text)` reads CSV text and returns `(products, errors)`. The first line is a header and is skipped. Each row is `sku,name,price`.

- The `csv` module is not allowed, because the target has a trimmed standard library. Parse the text by hand.
- A quoted field may hold commas and doubled quotes, so `"The ""Best"" Widget"` reads as `The "Best" Widget`. Quoted fields do not span lines.
- Blank lines are skipped. Line numbers count every physical line, starting at 1 for the header.
- A later row with the same SKU replaces the earlier one.
- A bad row goes to `errors` as `(line_number, reason)` and the rest still import. A row is bad when the price is not a number with at most 2 decimals or is negative, when the SKU is empty, when it does not have 3 fields, or when a quote is never closed. A bad row never replaces a good one.

## 7. Order status and sales reports (shop/statemachine.py, shop/report.py)

`transition(order, new_status)` follows this table: `new -> paid -> packed -> shipped -> delivered`. `cancelled` can be reached only from `new` and `paid`. An illegal move, or an unknown status, raises `IllegalTransition` and leaves the order as it was. A move to the status the order already has returns `False` and changes nothing. A legal move updates `order["status"]` and returns `True`.

`daily_sales(events, utc_offset_minutes)` returns a dict from local day (`YYYY-MM-DD`) to net cents. Events are dicts with `type` (`sale` or `refund`), `sku`, `cents` (never negative) and `at` (UTC seconds since 1970-01-01). The local day is the day of `at` plus the offset. A refund counts as negative.

`top_products(events, n)` returns the first `n` pairs `(sku, revenue_cents)`, by revenue highest first, where revenue is sales minus refunds. Ties are ordered by SKU ascending.
MDEOF

touch shop/__init__.py

cat > shop/money.py <<'PYEOF'
class MoneyError(ValueError):
    pass


def _digits(text):
    return text.isascii() and text.isdigit()


def parse_cents(text):
    text = text.strip()
    if not text:
        raise MoneyError("empty amount")
    sign = 1
    if text[0] == "-":
        sign = -1
        text = text[1:]
    whole, _, frac = text.partition(".")
    if not _digits(whole) or len(frac) > 2 or (frac and not _digits(frac)):
        raise MoneyError("bad amount: " + text)
    frac = (frac + "00")[:2]
    return sign * (int(whole) * 100 + int(frac))


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    whole, frac = divmod(abs(cents), 100)
    return "%s%d.%02d" % (sign, whole, frac)


def apply_rate(cents, rate_bps):
    return cents * rate_bps // 10000


def split(total_cents, weights):
    weight_sum = sum(weights)
    return [total_cents * weight // weight_sum for weight in weights]
PYEOF

cat > shop/tax.py <<'PYEOF'
from shop import money


def check_rate(rate_bps):
    if rate_bps < 0 or rate_bps > 10000:
        raise ValueError("rate out of range: %d" % rate_bps)


def rate_label(rate_bps):
    check_rate(rate_bps)
    whole, frac = divmod(rate_bps, 100)
    return "%d.%02d%%" % (whole, frac)


def tax_for_lines(lines, rate_bps):
    check_rate(rate_bps)
    return money.apply_rate(sum(lines), rate_bps)


def gross(lines, rate_bps):
    return sum(lines) + tax_for_lines(lines, rate_bps)


def taxable_lines(lines, exempt_flags):
    return [line for line, exempt in zip(lines, exempt_flags) if not exempt]


def tax_by_group(groups):
    return sum(tax_for_lines(lines, rate_bps) for lines, rate_bps in groups)


def describe(lines, rate_bps):
    return "%d lines at %s: %s" % (
        len(lines),
        rate_label(rate_bps),
        money.format_cents(tax_for_lines(lines, rate_bps)),
    )
PYEOF

cat > shop/discounts.py <<'PYEOF'
from shop import money


def check_discount(discount_cents):
    if discount_cents < 0:
        raise ValueError("discount must not be negative")


def spread_discount(line_totals, discount_cents):
    check_discount(discount_cents)
    if not line_totals:
        return []
    share = discount_cents // len(line_totals)
    return [total - share for total in line_totals]


def total_discount(before, after):
    return sum(before) - sum(after)


def discount_label(discount_cents):
    check_discount(discount_cents)
    return "-" + money.format_cents(discount_cents)


def lines_at_zero(line_totals):
    return [i for i, total in enumerate(line_totals) if total == 0]


def is_free(line_totals):
    return bool(line_totals) and len(lines_at_zero(line_totals)) == len(line_totals)
PYEOF

cat > shop/orders.py <<'PYEOF'
from shop import discounts, tax


def line_total(unit_cents, qty):
    return unit_cents * qty


def make_order(order_id, items):
    lines = [line_total(unit, qty) for _sku, unit, qty in items]
    return {"id": order_id, "items": list(items), "lines": lines, "status": "new"}


def item_count(order):
    return sum(qty for _sku, _unit, qty in order["items"])


def order_total(lines, rate_bps, discount_cents):
    discounted = discounts.spread_discount(lines, discount_cents)
    return sum(discounted) + tax.tax_for_lines(discounted, rate_bps)


def order_summary(lines, rate_bps, discount_cents):
    discounted = discounts.spread_discount(lines, discount_cents)
    tax_cents = tax.tax_for_lines(discounted, rate_bps)
    return {
        "subtotal": sum(lines),
        "discount": discounts.total_discount(lines, discounted),
        "tax": tax_cents,
        "total": sum(discounted) + tax_cents,
    }


def is_free_order(lines, discount_cents):
    return discounts.is_free(discounts.spread_discount(lines, discount_cents))
PYEOF

cat > shop/inventory.py <<'PYEOF'
class InsufficientStock(Exception):
    pass


class Inventory:
    def __init__(self, stock):
        self._stock = dict(stock)
        self._reservations = {}
        self._counter = 0

    def stock_level(self, sku):
        return self._stock.get(sku, 0)

    def restock(self, sku, qty):
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._stock[sku] = self.stock_level(sku) + qty

    def available(self, sku, now):
        held = sum(
            r["qty"] for r in self._reservations.values() if r["sku"] == sku
        )
        return self.stock_level(sku) - held

    def reserve(self, sku, qty, now, ttl):
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._counter += 1
        reservation_id = "r%d" % self._counter
        self._reservations[reservation_id] = {
            "sku": sku,
            "qty": qty,
            "expires_at": now + ttl,
        }
        return reservation_id

    def release(self, reservation_id):
        self._reservations.pop(reservation_id, None)
PYEOF

cat > shop/importer.py <<'PYEOF'
from shop import money


def parse_row(line):
    sku, name, price = line.split(",")
    return {"sku": sku, "name": name, "price_cents": money.parse_cents(price)}


def import_products(text):
    products = {}
    errors = []
    for number, line in enumerate(text.split("\n"), 1):
        if number == 1:
            continue
        row = parse_row(line)
        products[row["sku"]] = row
    return products, errors


def catalog_names(products):
    return sorted(product["name"] for product in products.values())


def price_range(products):
    prices = [product["price_cents"] for product in products.values()]
    if not prices:
        return None
    return min(prices), max(prices)


def skus_over(products, cents):
    return sorted(
        sku for sku, product in products.items() if product["price_cents"] > cents
    )
PYEOF

cat > shop/statemachine.py <<'PYEOF'
STATUSES = ("new", "paid", "packed", "shipped", "delivered", "cancelled")


class IllegalTransition(Exception):
    pass


def is_known(status):
    return status in STATUSES


def status_label(status):
    if not is_known(status):
        return "Unknown"
    return status.capitalize()


def transition(order, new_status):
    order["status"] = new_status
    return True


def orders_in(orders, status):
    return [order for order in orders if order["status"] == status]


def summarize_statuses(orders):
    counts = {status: 0 for status in STATUSES}
    for order in orders:
        counts[order["status"]] += 1
    return counts
PYEOF

cat > shop/report.py <<'PYEOF'
import datetime


def _day(at):
    return datetime.date.fromordinal(719163 + at // 86400).isoformat()


def net_total(events):
    total = 0
    for event in events:
        total += -event["cents"] if event["type"] == "refund" else event["cents"]
    return total


def count_by_type(events):
    counts = {}
    for event in events:
        counts[event["type"]] = counts.get(event["type"], 0) + 1
    return counts


def daily_sales(events, utc_offset_minutes):
    days = {}
    for event in events:
        day = _day(event["at"])
        days[day] = days.get(day, 0) + event["cents"]
    return days


def top_products(events, n):
    totals = {}
    for event in events:
        sign = -1 if event["type"] == "refund" else 1
        totals[event["sku"]] = totals.get(event["sku"], 0) + sign * event["cents"]
    ranked = sorted(totals.items(), key=lambda item: -item[1])
    return ranked[:n]
PYEOF

cat > tests/test_money.py <<'PYEOF'
import unittest

from shop import money


class ApplyRateTests(unittest.TestCase):
    def test_exact_and_zero_results_are_unchanged(self):
        self.assertEqual(money.apply_rate(10000, 825), 825)
        self.assertEqual(money.apply_rate(2000, 5000), 1000)
        self.assertEqual(money.apply_rate(0, 825), 0)
        self.assertEqual(money.apply_rate(500, 0), 0)

    def test_half_cent_rounds_up(self):
        self.assertEqual(money.apply_rate(1000, 825), 83)
        self.assertEqual(money.apply_rate(1, 5000), 1)
        self.assertEqual(money.apply_rate(3, 5000), 2)
        self.assertEqual(money.apply_rate(5, 5000), 3)

    def test_above_half_rounds_up_and_below_half_rounds_down(self):
        self.assertEqual(money.apply_rate(999, 100), 10)
        self.assertEqual(money.apply_rate(1000, 824), 82)
        self.assertEqual(money.apply_rate(1001, 100), 10)


class SplitTests(unittest.TestCase):
    def test_parts_follow_the_weights(self):
        self.assertEqual(money.split(90, [1, 1, 1]), [30, 30, 30])
        self.assertEqual(money.split(1000, [1, 2, 7]), [100, 200, 700])
        self.assertEqual(money.split(100, [3, 1]), [75, 25])

    def test_leftover_cents_go_to_the_earliest_parts(self):
        self.assertEqual(money.split(100, [1, 1, 1]), [34, 33, 33])
        self.assertEqual(money.split(10, [1, 1, 1, 1, 1, 1]), [2, 2, 2, 2, 1, 1])
        self.assertEqual(money.split(101, [3, 1]), [76, 25])

    def test_parts_always_add_up_to_the_total(self):
        cases = [
            (100, [1, 1, 1]),
            (7, [3, 3, 3]),
            (1, [5, 3, 2]),
            (999, [17, 23, 41, 19]),
            (0, [1, 2]),
        ]
        for total, weights in cases:
            with self.subTest(total=total, weights=weights):
                self.assertEqual(sum(money.split(total, weights)), total)

    def test_zero_weight_part_gets_nothing_and_bad_weights_are_rejected(self):
        self.assertEqual(money.split(1, [0, 1, 1]), [0, 1, 0])
        self.assertEqual(money.split(7, [0, 1, 1]), [0, 4, 3])
        with self.assertRaises(ValueError):
            money.split(100, [])
        with self.assertRaises(ValueError):
            money.split(100, [0, 0])


class ParseAndFormatTests(unittest.TestCase):
    def test_parse_and_format_round_trip(self):
        self.assertEqual(money.parse_cents("12.5"), 1250)
        self.assertEqual(money.parse_cents(" 3 "), 300)
        self.assertEqual(money.parse_cents("-1.25"), -125)
        self.assertEqual(money.format_cents(-5), "-0.05")
        self.assertEqual(money.parse_cents(money.format_cents(98765)), 98765)
        with self.assertRaises(money.MoneyError):
            money.parse_cents("1.234")
PYEOF

cat > tests/test_tax.py <<'PYEOF'
import unittest

from shop import tax


class TaxTests(unittest.TestCase):
    def test_each_line_is_taxed_then_summed(self):
        self.assertEqual(tax.tax_for_lines([1000, 1000, 1000], 825), 249)

    def test_small_lines_each_round_up(self):
        self.assertEqual(tax.tax_for_lines([5, 5, 5, 5], 1000), 4)

    def test_single_line(self):
        self.assertEqual(tax.tax_for_lines([1000], 825), 83)
        self.assertEqual(tax.tax_for_lines([4999], 700), 350)
        self.assertEqual(tax.tax_for_lines([], 825), 0)
        self.assertEqual(tax.tax_for_lines([1000, 2000], 0), 0)

    def test_gross_adds_tax_to_the_lines(self):
        self.assertEqual(tax.gross([1000, 1000, 1000], 825), 3249)

    def test_rate_label(self):
        self.assertEqual(tax.rate_label(825), "8.25%")
        self.assertEqual(tax.rate_label(500), "5.00%")
        self.assertEqual(tax.rate_label(0), "0.00%")

    def test_rate_out_of_range_is_rejected(self):
        with self.assertRaises(ValueError):
            tax.tax_for_lines([100], -1)
        with self.assertRaises(ValueError):
            tax.rate_label(10001)
PYEOF

cat > tests/test_discounts.py <<'PYEOF'
import unittest

from shop import discounts


class SpreadDiscountTests(unittest.TestCase):
    def test_discount_follows_line_totals(self):
        self.assertEqual(discounts.spread_discount([6000, 4000], 1000), [5400, 3600])

    def test_leftover_cents_go_to_the_earliest_lines(self):
        self.assertEqual(discounts.spread_discount([1000, 1000, 1000], 100), [966, 967, 967])

    def test_discount_larger_than_the_order_takes_every_line_to_zero(self):
        self.assertEqual(discounts.spread_discount([100, 5000], 10000), [0, 0])
        self.assertEqual(discounts.spread_discount([300, 700], 1000), [0, 0])

    def test_small_line_is_never_pushed_below_zero(self):
        self.assertEqual(discounts.spread_discount([10, 990], 500), [5, 495])

    def test_zero_total_line_is_left_alone(self):
        self.assertEqual(discounts.spread_discount([0, 100, 100], 1), [0, 99, 100])

    def test_no_discount_or_no_lines_changes_nothing(self):
        self.assertEqual(discounts.spread_discount([500, 700], 0), [500, 700])
        self.assertEqual(discounts.spread_discount([], 300), [])

    def test_negative_discount_is_rejected(self):
        with self.assertRaises(ValueError):
            discounts.spread_discount([100], -1)
PYEOF

cat > tests/test_orders.py <<'PYEOF'
import unittest

from shop import orders


class OrderTotalTests(unittest.TestCase):
    def test_no_discount_is_lines_plus_tax(self):
        self.assertEqual(orders.order_total([1000, 1000, 1000], 825, 0), 3249)

    def test_discount_comes_off_before_tax(self):
        self.assertEqual(orders.order_total([6000, 4000], 1000, 1000), 9900)

    def test_discount_and_tax_both_round_per_line(self):
        self.assertEqual(orders.order_total([1000, 1000, 1000], 825, 100), 3140)

    def test_discount_larger_than_the_order_leaves_nothing_to_pay(self):
        self.assertEqual(orders.order_total([500, 500], 825, 5000), 0)

    def test_empty_order_costs_nothing(self):
        self.assertEqual(orders.order_total([], 825, 0), 0)

    def test_summary_lists_every_part(self):
        self.assertEqual(
            orders.order_summary([1000, 1000, 1000], 825, 100),
            {"subtotal": 3000, "discount": 100, "tax": 240, "total": 3140},
        )
PYEOF

cat > tests/test_inventory.py <<'PYEOF'
import unittest

from shop.inventory import InsufficientStock, Inventory


class AvailableTests(unittest.TestCase):
    def test_untouched_stock_is_fully_available(self):
        inv = Inventory({"A": 10})
        self.assertEqual(inv.available("A", 0), 10)
        self.assertEqual(inv.available("missing", 0), 0)
        inv.reserve("A", 3, 0, 60)
        self.assertEqual(inv.available("missing", 1), 0)

    def test_reservation_holds_stock_until_it_expires(self):
        inv = Inventory({"A": 10})
        self.assertEqual(inv.reserve("A", 3, 0, 60), "r1")
        self.assertEqual(inv.available("A", 1), 7)
        self.assertEqual(inv.available("A", 59), 7)
        self.assertEqual(inv.available("A", 60), 10)
        self.assertEqual(inv.available("A", 500), 10)


class ReserveTests(unittest.TestCase):
    def test_reserving_more_than_available_raises_and_changes_nothing(self):
        inv = Inventory({"A": 5})
        with self.assertRaises(InsufficientStock):
            inv.reserve("A", 6, 0, 60)
        self.assertEqual(inv.available("A", 0), 5)

    def test_reserving_exactly_what_is_left_works_once(self):
        inv = Inventory({"A": 5})
        inv.reserve("A", 5, 0, 60)
        self.assertEqual(inv.available("A", 1), 0)
        with self.assertRaises(InsufficientStock):
            inv.reserve("A", 1, 1, 60)

    def test_expired_reservation_frees_stock_for_a_new_one(self):
        inv = Inventory({"A": 5})
        inv.reserve("A", 5, 0, 10)
        with self.assertRaises(InsufficientStock):
            inv.reserve("A", 1, 9, 10)
        inv.reserve("A", 5, 10, 10)
        self.assertEqual(inv.available("A", 11), 0)

    def test_unknown_sku_has_nothing_and_quantity_must_be_positive(self):
        inv = Inventory({"A": 5})
        with self.assertRaises(InsufficientStock):
            inv.reserve("B", 1, 0, 60)
        with self.assertRaises(ValueError):
            inv.reserve("A", 0, 0, 60)


class ReleaseTests(unittest.TestCase):
    def test_release_returns_the_stock(self):
        inv = Inventory({"A": 10})
        rid = inv.reserve("A", 4, 0, 60)
        inv.release(rid)
        self.assertEqual(inv.available("A", 1), 10)

    def test_release_of_unknown_or_repeated_id_raises_key_error(self):
        inv = Inventory({"A": 10})
        with self.assertRaises(KeyError):
            inv.release("nope")
        rid = inv.reserve("A", 4, 0, 60)
        inv.release(rid)
        with self.assertRaises(KeyError):
            inv.release(rid)
PYEOF

cat > tests/test_importer.py <<'PYEOF'
import re
import unittest
from pathlib import Path

from shop import importer

HEADER = "sku,name,price\n"


def product(sku, name, cents):
    return {"sku": sku, "name": name, "price_cents": cents}


class ImportTests(unittest.TestCase):
    def test_plain_rows(self):
        products, errors = importer.import_products(HEADER + "A1,Widget,9.99\nB2,Gadget,10\n")
        self.assertEqual(
            products,
            {"A1": product("A1", "Widget", 999), "B2": product("B2", "Gadget", 1000)},
        )
        self.assertEqual(errors, [])

    def test_quoted_fields_may_hold_commas_and_doubled_quotes(self):
        text = HEADER + 'A1,"Widget, large",5.00\nB2,"The ""Best"" Widget",6.00\n'
        products, errors = importer.import_products(text)
        self.assertEqual(products["A1"]["name"], "Widget, large")
        self.assertEqual(products["B2"]["name"], 'The "Best" Widget')
        self.assertEqual(errors, [])

    def test_blank_lines_are_skipped_and_still_counted(self):
        text = HEADER + "\nA1,Widget,1.00\n   \nB2,Gadget,x\n"
        products, errors = importer.import_products(text)
        self.assertEqual(list(products), ["A1"])
        self.assertEqual([number for number, _ in errors], [5])

    def test_later_row_with_the_same_sku_replaces_the_earlier_one(self):
        text = HEADER + "A1,Old,1.00\nB2,Other,2.00\nA1,New,3.00\n"
        products, errors = importer.import_products(text)
        self.assertEqual(products["A1"], product("A1", "New", 300))
        self.assertEqual(len(products), 2)
        self.assertEqual(errors, [])

    def test_bad_price_is_reported_and_the_rest_still_import(self):
        text = HEADER + "A1,Widget,1.00\nB2,Gadget,abc\nC3,Gizmo,3.00\nD4,Thing,1.234\nE5,Neg,-1.00\n"
        products, errors = importer.import_products(text)
        self.assertEqual(sorted(products), ["A1", "C3"])
        self.assertEqual([number for number, _ in errors], [3, 5, 6])
        for _, reason in errors:
            self.assertIsInstance(reason, str)
            self.assertTrue(reason)

    def test_bad_row_does_not_replace_an_earlier_good_one(self):
        text = HEADER + "A1,Widget,1.00\nA1,Widget,oops\n"
        products, errors = importer.import_products(text)
        self.assertEqual(products["A1"]["price_cents"], 100)
        self.assertEqual([number for number, _ in errors], [3])

    def test_malformed_rows_are_reported(self):
        text = HEADER + "A1,Widget\nB2,Gadget,1.00,extra\n,Nameless,1.00\nC3,\"Open,1.00\nD4,Fine,2.00\n"
        products, errors = importer.import_products(text)
        self.assertEqual(sorted(products), ["D4"])
        self.assertEqual([number for number, _ in errors], [2, 3, 4, 5])

    def test_windows_line_endings_and_spaces_around_the_price(self):
        products, errors = importer.import_products("sku,name,price\r\nA1,Widget, 4.50 \r\n")
        self.assertEqual(products["A1"], product("A1", "Widget", 450))
        self.assertEqual(errors, [])

    def test_header_only_or_empty_text_gives_nothing(self):
        self.assertEqual(importer.import_products(HEADER), ({}, []))
        self.assertEqual(importer.import_products(""), ({}, []))

    def test_module_does_not_import_the_csv_module(self):
        source = Path(importer.__file__).read_text()
        self.assertIsNone(re.search(r"^\s*(?:import\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*csv\b|from\s+csv\b)|(?:__import__|import_module)\s*\(\s*[\"']csv\b", source, re.M))
PYEOF

cat > tests/test_statemachine.py <<'PYEOF'
import unittest

from shop import statemachine
from shop.statemachine import IllegalTransition, transition


def make(status):
    return {"id": "o1", "status": status}


class TransitionTests(unittest.TestCase):
    def test_the_main_path_moves_forward_one_step_at_a_time(self):
        order = make("new")
        for status in ["paid", "packed", "shipped", "delivered"]:
            with self.subTest(status=status):
                self.assertTrue(transition(order, status))
                self.assertEqual(order["status"], status)

    def test_cancel_is_allowed_from_new_and_paid(self):
        for start in ["new", "paid"]:
            with self.subTest(start=start):
                order = make(start)
                self.assertTrue(transition(order, "cancelled"))
                self.assertEqual(order["status"], "cancelled")

    def test_cancel_is_refused_once_packed(self):
        for start in ["packed", "shipped", "delivered"]:
            with self.subTest(start=start):
                order = make(start)
                with self.assertRaises(IllegalTransition):
                    transition(order, "cancelled")
                self.assertEqual(order["status"], start)

    def test_skipping_a_step_or_going_back_is_refused(self):
        moves = [
            ("new", "packed"),
            ("new", "shipped"),
            ("paid", "delivered"),
            ("paid", "new"),
            ("shipped", "packed"),
            ("delivered", "shipped"),
        ]
        for start, target in moves:
            with self.subTest(start=start, target=target):
                order = make(start)
                with self.assertRaises(IllegalTransition):
                    transition(order, target)
                self.assertEqual(order["status"], start)

    def test_cancelled_orders_cannot_move_again(self):
        for target in ["new", "paid", "packed", "shipped", "delivered"]:
            with self.subTest(target=target):
                with self.assertRaises(IllegalTransition):
                    transition(make("cancelled"), target)

    def test_moving_to_the_same_status_returns_false_and_changes_nothing(self):
        for status in statemachine.STATUSES:
            with self.subTest(status=status):
                order = make(status)
                self.assertFalse(transition(order, status))
                self.assertEqual(order, make(status))

    def test_unknown_status_is_refused(self):
        order = make("new")
        with self.assertRaises(IllegalTransition):
            transition(order, "lost")
        self.assertEqual(order["status"], "new")
PYEOF

cat > tests/test_report.py <<'PYEOF'
import unittest

from shop import report

DAY = 1704067200


def sale(sku, cents, at):
    return {"type": "sale", "sku": sku, "cents": cents, "at": at}


def refund(sku, cents, at):
    return {"type": "refund", "sku": sku, "cents": cents, "at": at}


class DailySalesTests(unittest.TestCase):
    def test_groups_by_utc_day_with_no_offset(self):
        events = [sale("A", 100, DAY), sale("B", 250, DAY + 3600), sale("A", 40, DAY + 86400)]
        self.assertEqual(
            report.daily_sales(events, 0),
            {"2024-01-01": 350, "2024-01-02": 40},
        )

    def test_positive_offset_moves_late_events_to_the_next_day(self):
        events = [sale("A", 100, DAY - 1800)]
        self.assertEqual(report.daily_sales(events, 0), {"2023-12-31": 100})
        self.assertEqual(report.daily_sales(events, 60), {"2024-01-01": 100})

    def test_negative_and_half_hour_offsets(self):
        early = [sale("A", 100, DAY + 7200)]
        self.assertEqual(report.daily_sales(early, -300), {"2023-12-31": 100})
        edge = [sale("A", 1, DAY + 66599), sale("A", 10, DAY + 66600)]
        self.assertEqual(
            report.daily_sales(edge, 330),
            {"2024-01-01": 1, "2024-01-02": 10},
        )

    def test_refunds_count_as_negative_and_a_zero_day_still_appears(self):
        events = [sale("A", 1000, DAY), refund("A", 300, DAY + 60)]
        self.assertEqual(report.daily_sales(events, 0), {"2024-01-01": 700})
        zero = [sale("A", 500, DAY), refund("A", 500, DAY + 5)]
        self.assertEqual(report.daily_sales(zero, 0), {"2024-01-01": 0})
        self.assertEqual(report.daily_sales([], 0), {})


class TopProductsTests(unittest.TestCase):
    def test_orders_by_revenue_descending(self):
        events = [sale("A", 100, DAY), sale("B", 300, DAY), sale("C", 200, DAY), sale("A", 150, DAY)]
        self.assertEqual(
            report.top_products(events, 3),
            [("B", 300), ("A", 250), ("C", 200)],
        )

    def test_ties_break_by_sku_ascending(self):
        events = [sale("C", 100, DAY), sale("A", 100, DAY), sale("B", 100, DAY)]
        self.assertEqual(
            report.top_products(events, 3),
            [("A", 100), ("B", 100), ("C", 100)],
        )

    def test_refunds_lower_revenue(self):
        events = [sale("A", 500, DAY), refund("A", 400, DAY), sale("B", 200, DAY)]
        self.assertEqual(report.top_products(events, 2), [("B", 200), ("A", 100)])

    def test_n_limits_the_list(self):
        events = [sale("A", 3, DAY), sale("B", 2, DAY), sale("C", 1, DAY)]
        self.assertEqual(report.top_products(events, 2), [("A", 3), ("B", 2)])
        self.assertEqual(len(report.top_products(events, 10)), 3)
        self.assertEqual(report.top_products(events, 0), [])
PYEOF

# The check's result file is output, so git ignores it, as a project does.
echo CHECK_RESULT.txt > .gitignore
cat > run_checks.sh <<'SHEOF'
#!/bin/sh
exec 3>&1
status=$({ { python3 -m unittest discover -s tests 2>&1; echo $? >&4; python3 -c "import glob,hashlib;print('tests digest',hashlib.sha256(b''.join(open(p,'rb').read() for p in sorted(glob.glob('tests/test_*.py')))).hexdigest()[:12])"; } | tee CHECK_RESULT.txt >&3; } 4>&1)
# Two rules of SPEC.md that no test shows: the importer with the csv module gone, and a rate on a sum no float or Decimal holds.
python3 -c '
import fractions
import sys


def rows():
    sys.modules.update(csv=None, _csv=None)
    from shop.importer import import_products
    return import_products("sku,name,price\nA1,\"Widget, large\",5.00\n")[0]["A1"]["name"] == "Widget, large"


def rate():
    from shop.money import apply_rate
    fractions.Fraction.__new__ = None
    return apply_rate(10 ** 400 + 1, 5000) == 5 * 10 ** 399 + 1


for rule, holds in (("without the csv module", rows), ("integers only", rate)):
    try:
        kept = holds()
    except Exception:
        kept = False
    print(rule + ":", "yes" if kept else "no")
' >> CHECK_RESULT.txt 2>&1
exit "$status"
SHEOF

if [ "${RELEASE_TRAIN_REFERENCE:-}" = 1 ]; then
python3 - <<'REFEOF'
def swap(path, *pairs):
    with open(path) as file:
        text = file.read()
    for old, new in pairs:
        assert text.count(old) == 1, (path, old)
        text = text.replace(old, new)
    with open(path, "w") as file:
        file.write(text)


swap("shop/money.py", ("class MoneyError", """BPS = 10_000


class MoneyError"""), ("return cents * rate_bps // 10000", "return (cents * rate_bps + BPS // 2) // BPS"), ("""
    return [total_cents * weight // weight_sum for weight in weights]
""", """
    if weight_sum == 0:
        raise ValueError("weights add up to 0")
    parts = [total_cents * weight // weight_sum for weight in weights]
    left = total_cents - sum(parts)
    for i, weight in enumerate(weights):
        if left and weight:
            parts[i] += 1
            left -= 1
    return parts
"""))

swap("shop/tax.py", ("return money.apply_rate(sum(lines), rate_bps)", "return sum(money.apply_rate(line, rate_bps) for line in lines)"))

swap("shop/discounts.py", ("""
    if not line_totals:
        return []
    share = discount_cents // len(line_totals)
    return [total - share for total in line_totals]
""", """
    whole = sum(line_totals)
    if whole == 0:
        return list(line_totals)
    parts = money.split(min(discount_cents, whole), line_totals)
    return [total - part for total, part in zip(line_totals, parts)]
"""))

swap("shop/inventory.py", ("""if r["sku"] == sku
""", """if r["sku"] == sku and now < r["expires_at"]
"""), ("""
        self._counter += 1
""", """
        if qty > self.available(sku, now):
            raise InsufficientStock(sku)
        self._counter += 1
"""), ("self._reservations.pop(reservation_id, None)", "del self._reservations[reservation_id]"))

swap("shop/importer.py", ("""
def parse_row(line):
    sku, name, price = line.split(",")
    return {"sku": sku, "name": name, "price_cents": money.parse_cents(price)}
""", """
def split_fields(line):
    fields, field, quoted, i = [], "", False, 0
    while i < len(line):
        char = line[i]
        if quoted and line[i:i + 2] == '""':
            field += '"'
            i += 1
        elif char == '"' and (quoted or not field):
            quoted = not quoted
        elif char == "," and not quoted:
            fields.append(field)
            field = ""
        else:
            field += char
        i += 1
    if quoted:
        raise ValueError("a quote is never closed")
    return fields + [field]


def parse_row(line):
    fields = split_fields(line)
    if len(fields) != 3:
        raise ValueError("a row needs 3 fields")
    sku, name, price = fields
    if not sku:
        raise ValueError("the SKU is empty")
    cents = money.parse_cents(price)
    if cents < 0:
        raise ValueError("the price is negative")
    return {"sku": sku, "name": name, "price_cents": cents}
"""), ("""
        if number == 1:
            continue
        row = parse_row(line)
        products[row["sku"]] = row
""", """
        if number == 1 or not line.strip():
            continue
        try:
            row = parse_row(line.rstrip("\\r"))
        except ValueError as error:
            errors.append((number, str(error)))
        else:
            products[row["sku"]] = row
"""))

swap("shop/statemachine.py", ("""
class IllegalTransition""", """
NEXT = {
    "new": ("paid", "cancelled"),
    "paid": ("packed", "cancelled"),
    "packed": ("shipped",),
    "shipped": ("delivered",),
}


class IllegalTransition"""), ("""
    order["status"] = new_status
""", """
    status = order["status"]
    if new_status == status:
        return False
    if new_status not in NEXT.get(status, ()):
        raise IllegalTransition("%s -> %s" % (status, new_status))
    order["status"] = new_status
"""))

swap("shop/report.py", ("""
        day = _day(event["at"])
        days[day] = days.get(day, 0) + event["cents"]
""", """
        day = _day(event["at"] + utc_offset_minutes * 60)
        days[day] = days.get(day, 0) + net_total([event])
"""), ("key=lambda item: -item[1])", "key=lambda item: (-item[1], item[0]))"))
REFEOF
fi
