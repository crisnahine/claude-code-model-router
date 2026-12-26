"""Messages that show up on the phone of somebody who has the app."""
import json
from typing import Dict, List

from flagkit import flags

from services.common.context import RequestContext

MOST_BYTES = 4096


def payload(ctx: RequestContext, title: str, body: str, link: str) -> Dict:
    """Version 2 has the buttons "show ticket" and "change booking" under the text. Older apps ignore what they don't
    know, but the push service refuses anything above 4 kB, so the text gives way."""
    message = {"title": title, "body": body, "link": link}
    if flags.is_on("notify.push-v2", fallback=False, **ctx.flag_args()):
        message["actions"] = [{"id": "ticket", "link": f"{link}/ticket"}, {"id": "change", "link": f"{link}/change"}]
    while len(json.dumps(message).encode("utf-8")) > MOST_BYTES:
        message["body"] = message["body"][:-50].rstrip()
    return message


def by_platform(devices: List[Dict]) -> Dict[str, List[str]]:
    """Device tokens for each platform; a token that was used twice is sent once."""
    out: Dict[str, List[str]] = {}
    for device in devices:
        tokens = out.setdefault(device["platform"], [])
        if device["token"] not in tokens:
            tokens.append(device["token"])
    return out
