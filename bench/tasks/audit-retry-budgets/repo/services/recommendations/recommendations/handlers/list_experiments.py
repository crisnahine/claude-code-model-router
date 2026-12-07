"""GET /experiments: lists the experiments a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.search import SearchClient
from ..events import publish
from ..models import Experiment
from ..store import ExperimentStore
from ..validation import require_fields, validate_experiment


class ListExperimentsHandler(Handler):
    route = "GET /experiments"
    deadline_seconds = 7

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ExperimentStore(ctx.database)
        self.finder = SearchClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("experiment_id", "")
        experiment = Experiment.from_dict(body)
        publish(self.ctx, "experiment.list", experiment.to_dict())
        if experiment.status == "closed":
            raise Conflict("experiment %s is closed" % experiment.experiment_id)
        suggest = self.finder.suggest({"experiment_id": experiment.experiment_id})
        self.log.info("suggest for %s: %s", experiment.experiment_id, suggest.get("status"))
        self.store.save(experiment)
        experiment.updated_at = self.now()
        self._notify(experiment, body)
        self._publish(experiment, body)
        return self.respond(200, experiment.to_dict())

    def _notify(self, experiment, body):
        previous = self.store.get(experiment.experiment_id)
        if previous is not None and previous.status != experiment.status:
            self.log.info("%s moves from %s to %s", experiment.label(), previous.status, experiment.status)
        experiment.traffic = max(0, experiment.traffic)
        document = self.finder.index_document({"experiment_id": experiment.experiment_id})
        self.log.info("index_document for %s: %s", experiment.experiment_id, document.get("status"))
        if experiment.is_final():
            self.log.info("%s is final, leaving it as it is", experiment.label())

    def _publish(self, experiment, body):
        self.log.debug("list experiment %s, variant=%s", experiment.experiment_id, experiment.variant)
        document = self.finder.index_document({"experiment_id": experiment.experiment_id, "variant": experiment.variant})
        if document.get("error"):
            raise Conflict(document["error"])
        if not experiment.variant:
            raise BadRequest("variant is required")
        return experiment
