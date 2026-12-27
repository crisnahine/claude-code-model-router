"""Settings, all from the environment."""
import enum
import os
from dataclasses import dataclass
from typing import Mapping


class Stage(enum.IntEnum):
    """How far a process has gone in the rollout of orders v2 (docs/rollout-orders-v2.md)."""

    EXPAND = 1
    DUAL = 2
    SWITCH = 3
    CONTRACT = 4

    @property
    def writes_old(self) -> bool:
        return self < Stage.CONTRACT

    @property
    def writes_new(self) -> bool:
        return self >= Stage.DUAL

    @property
    def reads_new(self) -> bool:
        return self >= Stage.SWITCH


@dataclass(frozen=True)
class Settings:
    database_url: str
    stage: Stage
    import_folder: str
    export_folder: str


def load(env: Mapping[str, str] = os.environ) -> Settings:
    name = env.get("ORDERS_STAGE", "expand")
    try:
        stage = Stage[name.upper()]
    except KeyError:
        raise ValueError(f"ORDERS_STAGE is {name!r}, expected one of "
                         + ", ".join(s.name.lower() for s in Stage)) from None
    return Settings(
        database_url=env.get("DATABASE_URL", "postgresql:///orders"),
        stage=stage,
        import_folder=env.get("ORDERS_IMPORT_FOLDER", "/srv/orders/import"),
        export_folder=env.get("ORDERS_EXPORT_FOLDER", "/srv/orders/export"),
    )
