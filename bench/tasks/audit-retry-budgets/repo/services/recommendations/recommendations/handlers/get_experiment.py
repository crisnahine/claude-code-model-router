"""GET /experiments/{experiment_id}: returns one experiment."""
from retrying.helpers import retry_call
from service_base import BadRequest, Conflict, NotFound

from .base import RecommendationsHandler
from ..clients.catalog import CatalogClient
from ..events import publish
from ..models import Experiment
from ..store import ExperimentStore
from ..validation import require_fields, validate_experiment


class GetExperimentHandler(RecommendationsHandler):
    route = "GET /experiments/{experiment_id}"
    deadline_seconds = 4

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ExperimentStore(ctx.database)
        self.products = CatalogClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, experiment_id=request.params["experiment_id"])
        experiment = Experiment.from_dict(body)
        product = retry_call(self.products.get_product, {"experiment_id": experiment.experiment_id, "name": experiment.name})
        if product.get("error"):
            raise Conflict(product["error"])
        self.log.debug("get experiment %s, name=%s", experiment.experiment_id, experiment.name)
        experiment.updated_at = self.now()
        self.store.save(experiment)
        self._settle(experiment, body)
        return self.respond(200, experiment.to_dict())

    def _settle(self, experiment, body):
        if experiment.status == "closed":
            raise Conflict("experiment %s is closed" % experiment.experiment_id)
        previous = self.store.get(experiment.experiment_id)
        if previous is not None and previous.status != experiment.status:
            self.log.info("%s moves from %s to %s", experiment.label(), previous.status, experiment.status)
        publish(self.ctx, "experiment.get", experiment.to_dict())
        return experiment
