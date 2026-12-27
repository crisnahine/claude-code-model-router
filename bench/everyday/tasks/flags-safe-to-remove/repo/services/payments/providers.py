"""The companies that move the money, and which of them gets a payment."""
from dataclasses import dataclass
from typing import Dict, List

from flagkit import flags

from services.common.context import RequestContext


@dataclass(frozen=True)
class Provider:
    name: str
    currencies: frozenset
    fixed_pence: int
    per_mille: int

    def cost(self, amount_pence: int) -> int:
        return self.fixed_pence + amount_pence * self.per_mille // 1000


PROVIDERS: Dict[str, Provider] = {
    p.name: p
    for p in (
        Provider("kestrel", frozenset({"GBP", "EUR"}), 12, 11),
        Provider("oakpay", frozenset({"GBP"}), 5, 14),
        Provider("lumen", frozenset({"EUR", "DKK", "NOK"}), 20, 9),
    )
}


def available(ctx: RequestContext, currency: str) -> List[Provider]:
    """The providers that take this currency and are switched on for the tenant."""
    out = []
    for name, provider in PROVIDERS.items():
        if currency not in provider.currencies:
            continue
        if flags.is_on(f"payments.provider.{name}", fallback=name == "kestrel", **ctx.flag_args()):
            out.append(provider)
    return out


def cheapest(ctx: RequestContext, amount_pence: int, currency: str) -> Provider:
    candidates = available(ctx, currency)
    if not candidates:
        raise LookupError(f"nobody takes {currency} for {ctx.tenant}")
    return min(candidates, key=lambda p: (p.cost(amount_pence), p.name))
