"""POST /experiments/{experiment_id}/sync: brings an experiment in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound

from .base import RecommendationsHandler
from ..clients.accounts import AccountsClient
from ..clients.search import SearchClient
from ..events import publish
from ..models import Experiment
from ..store import ExperimentStore
from ..validation import require_fields, validate_experiment


class SyncExperimentHandler(RecommendationsHandler):
    route = "POST /experiments/{experiment_id}/sync"
    deadline_seconds = 11

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = ExperimentStore(ctx.database)
        self.accounts = AccountsClient(ctx)
        self.search = SearchClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, experiment_id=request.params["experiment_id"])
        experiment = Experiment.from_dict(body)
        if experiment.status != "closed":
            account = self.accounts.close_account({"experiment_id": experiment.experiment_id, "variant": experiment.variant})
            self.log.debug("close_account answered for %s", experiment.experiment_id)
        if body.get("dry_run") is not True:
            members = self.accounts.list_members({"experiment_id": experiment.experiment_id, "variant": experiment.variant})
            self.log.debug("list_members answered for %s", experiment.experiment_id)
        publish(self.ctx, "experiment.sync", experiment.to_dict())
        document = self.search.index_document({"experiment_id": experiment.experiment_id})
        if not experiment.variant:
            raise BadRequest("variant is required")
        self._record(experiment, body)
        return self.respond(200, experiment.to_dict())

    def _record(self, experiment, body):
        previous = self.store.get(experiment.experiment_id)
        if previous is not None and previous.status != experiment.status:
            self.log.info("%s moves from %s to %s", experiment.label(), previous.status, experiment.status)
        self.store.save(experiment)
        experiment.updated_at = self.now()
        if experiment.status == "closed":
            raise Conflict("experiment %s is closed" % experiment.experiment_id)
        return experiment
