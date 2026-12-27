"""The racks and their arms."""
import json
import math
from pathlib import Path

RACKS = Path(__file__).resolve().parent.parent / "data" / "racks.json"


def load(path=RACKS):
    """name -> {"arms": how many, "carries": kilos on one arm}"""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def span(length):
    """How many arms a bundle of this length lies on."""
    return max(2, math.ceil(length / 1000))


def arms_from(arm, length):
    """The arms of a bundle of this length whose lowest arm is `arm`."""
    return range(arm, arm + span(length))
