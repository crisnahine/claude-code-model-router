"""Payment with the wallet on a phone."""
import base64
import binascii
import json
from typing import List, Optional

from flagkit import flags

from services.common.context import RequestContext

WALLET_LIMIT_PENCE = 200_000


def methods(ctx: RequestContext, total_pence: int, device_has_wallet: bool) -> List[str]:
    """The ways to pay, in the order the shop shows them."""
    out = ["card"]
    if ctx.locale == "nl":
        out.append("bank-transfer")
    wallet_on = flags.is_on("payments.wallet-pay", fallback=True, **ctx.flag_args())
    if wallet_on and device_has_wallet and total_pence <= WALLET_LIMIT_PENCE:
        out.insert(0, "wallet")
    return out


def read_token(blob: str) -> Optional[dict]:
    """The wallet hands us a base64 text with JSON inside. We need the network and the reference, and give up on a
    token without them."""
    try:
        token = json.loads(base64.b64decode(blob, validate=True))
    except (binascii.Error, ValueError):
        return None
    if not isinstance(token, dict) or not {"network", "reference"} <= set(token):
        return None
    return {"network": str(token["network"]).lower(), "reference": str(token["reference"])}
