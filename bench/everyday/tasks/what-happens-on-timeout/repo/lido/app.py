"""The application: the parts that the services share, and the way from a request to an answer."""
import json
import logging
from pathlib import Path

from lido import config
from lido.clock import Clock
from lido.payments.providers import Cardanell, Monteveil
from lido.payments.service import PaymentService
from lido.payments.transport import HttpTransport
from lido.web import errors, router

log = logging.getLogger("lido")
TEXTS = Path(__file__).resolve().parent / "i18n"


class App:
    def __init__(self, settings: dict, db, clock=None, transport=None):
        self.settings = settings
        self.db = db
        self.clock = clock or Clock()
        transport = transport or HttpTransport()
        payments = settings["payments"]
        self.payments = PaymentService(
            db, self.clock, payments["policies"],
            Monteveil(transport, payments["monteveil"], payments["timeouts"]),
            Cardanell(transport, payments["cardanell"], payments["timeouts"]))
        self.texts = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in TEXTS.glob("*.json")}

    def handle(self, request):
        """Answer a request. Every exception ends here."""
        overrides = {}
        try:
            route, arguments = router.match(request.method, request.path)
            overrides = route.errors
            answer = route.handler(self, request, **arguments)
        except Exception as exc:  # the last stop before the client
            answer = errors.answer_for(exc, overrides)
            level = logging.ERROR if answer.status == 500 else logging.INFO
            log.log(level, "%s %s -> %s %s", request.method, request.path, answer.status, answer.key, exc_info=level > 30)
        answer.text = self.text(answer.key, request.language)
        return answer

    def text(self, key: str, language: str) -> str:
        table = self.texts.get(language) or self.texts[self.settings["shop"]["default_language"]]
        return table[key]


def create(environment: str = None, dsn: str = "") -> App:
    """The app as it runs on a server."""
    from lido.db import Database
    return App(config.load(environment), Database(dsn))
