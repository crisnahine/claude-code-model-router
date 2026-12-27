"""One setting, as it passes from module to module."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Setting:
    text: str
    origin: str  # where it was set, such as env/staging.conf:12
    raw: str = ""  # the text before its references were filled in
