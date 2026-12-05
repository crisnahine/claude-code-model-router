"""What a running service hands its handlers, jobs and clients."""
import logging
import os
from pathlib import Path

from config import load


class Context:
    def __init__(self, service_dir, env=None):
        self.env = env or os.environ.get("APP_ENV", "development")
        self.settings = load(Path(service_dir), self.env)
        self.outbox = []

    @property
    def database(self):
        raise NotImplementedError("the database connection is wired up by the deployment")

    def logger(self, name):
        return logging.getLogger(f"{self.settings.get('service', 'service')}.{name}")

    def queue(self, name):
        raise NotImplementedError("queues are wired up by the deployment")
