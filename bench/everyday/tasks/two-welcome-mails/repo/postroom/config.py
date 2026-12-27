"""The settings, from the environment."""
import os
from dataclasses import dataclass

SENDER = "Tansy & Rook <hello@tansyrook.example>"


@dataclass(frozen=True)
class Settings:
    database: str
    relay_url: str
    relay_token: str
    worker: str


def from_environment(environ=os.environ) -> Settings:
    return Settings(database=environ.get("POSTROOM_DATABASE", "postroom.sqlite3"),
                    relay_url=environ.get("POSTROOM_RELAY_URL", "https://relay.pennant.example"),
                    relay_token=environ.get("POSTROOM_RELAY_TOKEN", ""), worker=environ.get("POSTROOM_WORKER", "mail-1"))
