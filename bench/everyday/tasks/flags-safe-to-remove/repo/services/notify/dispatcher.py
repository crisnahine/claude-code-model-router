"""Decides over which channel a message goes, and when."""
import datetime as dt
import json
from pathlib import Path
from typing import Dict, List, Optional

from flagkit import flags

from services.common.context import RequestContext

SETTINGS = json.loads((Path(__file__).parent / "channels.json").read_text(encoding="utf-8"))
CHANNELS: Dict[str, dict] = {channel["name"]: channel for channel in SETTINGS["channels"]}


def active_rules(ctx: RequestContext, channel: dict) -> List[dict]:
    """The rules of a channel. A rule without a flag always counts."""
    return [
        rule for rule in channel["rules"]
        if rule["flag"] is None or flags.is_on(rule["flag"], fallback=rule["fallback"], **ctx.flag_args())
    ]


def clock(text: str) -> dt.time:
    hours, minutes = text.split(":")
    return dt.time(int(hours), int(minutes))


def send_at(ctx: RequestContext, channel_name: str, now: dt.datetime, last_sent: Optional[dt.datetime]) -> dt.datetime:
    """The first moment at which the channel's rules let a message go."""
    when = now
    for rule in active_rules(ctx, CHANNELS[channel_name]):
        if rule["rule"] == "one-per-hour" and last_sent is not None:
            when = max(when, last_sent + dt.timedelta(hours=1))
        if rule["rule"] == "quiet-hours":
            start, end = clock(rule["from"]), clock(rule["to"])
            if when.time() >= start:
                when = dt.datetime.combine(when.date() + dt.timedelta(days=1), end)
            elif when.time() < end:
                when = dt.datetime.combine(when.date(), end)
    return when


def gateway(ctx: RequestContext) -> str:
    """Where a text message is handed over. The old gateway belongs to the phone company that we left."""
    if flags.is_on("notify.legacy-sms-gateway", fallback=False, **ctx.flag_args()):
        return "smpp://sms-old.internal:2775"
    return "https://messages.internal/v1/sms"


def fit(channel_name: str, text: str) -> str:
    longest = CHANNELS[channel_name]["longest"]
    return text if len(text) <= longest else text[:longest - 1].rstrip() + "…"
