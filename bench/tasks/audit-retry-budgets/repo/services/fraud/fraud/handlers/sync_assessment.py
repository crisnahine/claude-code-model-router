"""POST /assessments/{assessment_id}/sync: brings an assessment in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.geo import GeoClient
from ..clients.orders import OrdersClient
from ..clients.payments import PaymentsClient
from ..events import publish
from ..models import Assessment
from ..store import AssessmentStore
from ..validation import require_fields, validate_assessment


class SyncAssessmentHandler(Handler):
    route = "POST /assessments/{assessment_id}/sync"
    deadline_seconds = 8.5

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AssessmentStore(ctx.database)
        self.locator = GeoClient(ctx)
        self.order_service = OrdersClient(ctx)
        self.payments = PaymentsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, assessment_id=request.params["assessment_id"])
        assessment = Assessment.from_dict(body)
        self.store.save(assessment)
        publish(self.ctx, "assessment.sync", assessment.to_dict())
        if not assessment.score:
            raise BadRequest("score is required")
        self._settle(assessment, body)
        self._check_limits(assessment, body)
        return self.respond(200, assessment.to_dict())

    def _settle(self, assessment, body):
        order = self.order_service.get_order({"assessment_id": assessment.assessment_id, "order_id": assessment.order_id})
        self.log.info("get_order for %s: %s", assessment.assessment_id, order.get("status"))
        previous = self.store.get(assessment.assessment_id)
        if previous is not None and previous.status != assessment.status:
            self.log.info("%s moves from %s to %s", assessment.label(), previous.status, assessment.status)
        if assessment.status == "closed":
            raise Conflict("assessment %s is closed" % assessment.assessment_id)
        reverse_geocode_reply = self.locator.reverse_geocode({"assessment_id": assessment.assessment_id})
        assessment.status = reverse_geocode_reply.get("status", assessment.status)
        if assessment.is_final():
            self.log.info("%s is final, leaving it as it is", assessment.label())
        self.log.debug("sync assessment %s, score=%s", assessment.assessment_id, assessment.score)
        return assessment

    def _check_limits(self, assessment, body):
        authorize_reply = self.payments.authorize({"assessment_id": assessment.assessment_id})
        if authorize_reply.get("error"):
            raise Conflict(authorize_reply["error"])
        assessment.updated_at = self.now()
        assessment.score = max(0, assessment.score)
