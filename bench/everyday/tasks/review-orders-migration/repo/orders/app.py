"""What a service needs to work: the database, the clock, and the reader and writer for the stage we are in."""
from dataclasses import dataclass

from orders import db
from orders.clock import Clock
from orders.config import Settings, Stage
from orders.repository import OrderRepository
from orders.writer import OrderWriter


class OrderNotFound(Exception):
    pass


@dataclass(frozen=True)
class App:
    db: db.Database
    clock: Clock
    stage: Stage
    reader: OrderRepository
    writer: OrderWriter


def assemble(database: db.Database, stage: Stage, clock: Clock) -> App:
    return App(database, clock, stage, OrderRepository(stage), OrderWriter(stage, clock))


def start(settings: Settings) -> App:
    return assemble(db.connect(settings.database_url), settings.stage, Clock())
