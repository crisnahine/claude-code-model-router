"""Prices an order by the 2027 policy (docs/pricing/policy-2027.md). The numbers in brackets are its sections."""
from counter import catalog, customers, delivery, orders, policy
from counter.money import round_half_up


def spread(amount, parts):
    """An amount shared out in proportion to parts, in whole pence (1.3)."""
    whole = sum(parts)
    shares = [amount * part // whole for part in parts]
    lost = [amount * part % whole for part in parts]
    for at in sorted(range(len(parts)), key=lambda i: (-lost[i], i))[:amount - sum(shares)]:
        shares[at] += 1
    return shares


class Line:
    def __init__(self, sku, quantity):
        self.product = catalog.product(sku)
        self.quantity = quantity
        self.contract = self.promoted = False
        self.gross = self.discount = self.rebate = 0

    def price(self, account, tier, date, ordered, promotion):
        """The gross amount and the discount, before the limit of the promotion (2 to 5.2)."""
        product = self.product
        contract = policy.contract_price(account, product.sku, ordered, date)
        if contract is not None:
            self.contract = True
            self.gross = round_half_up(self.quantity * contract, product.per)
            return
        column = sum(ordered >= start for start in policy.BREAKS[product.family]) - 1
        while product.prices[column] is None:
            column -= 1
        self.gross = round_half_up(self.quantity * product.prices[column], product.per)
        percent = 0
        if tier and not product.net:
            percent = policy.TRADE[product.family][tier]
            if column == 2:
                percent = max(0, percent - policy.LAST_COLUMN_LESS)
        if promotion and promotion.covers(product) and promotion.off > percent:
            percent, self.promoted = promotion.off, True
        self.discount = round_half_up(self.gross * percent, 1000)
        if product.sku in policy.FLOORS:
            floor = round_half_up(self.quantity * policy.FLOORS[product.sku], product.per)
            self.discount = max(0, min(self.discount, self.gross - floor))

    @property
    def discounted(self):
        return self.gross - self.discount

    @property
    def net(self):
        return self.discounted - self.rebate

    @property
    def earns_rebate(self):
        return not self.contract and not self.product.net

    def entry(self):
        return {"sku": self.product.sku, "quantity": self.quantity, "gross": self.gross, "discount": self.discount,
                "rebate": self.rebate, "net": self.net}


def limit_promotion(lines, most):
    """Cut the discounts of a promotion to its limit (5.3)."""
    discounts = [line.discount for line in lines]
    if most is not None and sum(discounts) > most:
        for line, share in zip(lines, spread(most, discounts)):
            line.discount = share


def give_rebate(lines):
    """The order rebate, over the lines that earn it (6)."""
    amounts = [line.discounted for line in lines]
    base = sum(amounts)
    percent = next((off for start, off in policy.REBATES if base >= start), 0)
    if percent:
        rebate = min(round_half_up(base * percent, 1000), policy.REBATE_MOST)
        for line, share in zip(lines, spread(rebate, amounts)):
            line.rebate = share


def quote(order):
    """The quote for an order. Both are dicts, and every amount is in pence (docs/quote-format.md)."""
    customer = customers.customer(order.get("customer"))
    lines = [Line(sku, quantity) for sku, quantity in orders.check_lines(order)]
    collected = order["delivery"]["method"] == "collect"
    zone = None if collected else delivery.zone(order["delivery"].get("postcode"))
    promotion = policy.promotion(order.get("promotion"), order["date"])

    ordered = {}
    for line in lines:
        ordered[line.product.sku] = ordered.get(line.product.sku, 0) + line.quantity
    for line in lines:
        line.price(customer.id, customer.tier, order["date"], ordered[line.product.sku], promotion)
    promoted = [line for line in lines if line.promoted and line.discount]
    if promoted:
        limit_promotion(promoted, promotion.most)
    else:
        give_rebate([line for line in lines if line.earns_rebate])

    goods = sum(line.net for line in lines)
    small = 0
    if goods < policy.SMALL_ORDER_BELOW and not collected and customer.tier != "Gold":
        small = policy.SMALL_ORDER_CHARGE
    carriage = 0
    if not collected:
        weight = sum(line.quantity * line.product.grams * 100 // line.product.per for line in lines)
        carriage = delivery.charge(zone, goods, weight, any(line.product.long for line in lines))
    taxed = sum(line.net for line in lines if not line.product.zero_rated)
    if not all(line.product.zero_rated for line in lines):
        taxed += small + carriage
    vat = taxed * policy.VAT_PERCENT // 100
    return {"customer": customer.id, "date": order["date"], "promotion": promotion.code if promoted else None,
            "lines": [line.entry() for line in lines], "goods": goods, "rebate": sum(line.rebate for line in lines),
            "small_order_charge": small, "delivery": carriage, "vat": vat, "total": goods + small + carriage + vat}
