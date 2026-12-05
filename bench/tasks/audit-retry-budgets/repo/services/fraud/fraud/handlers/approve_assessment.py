"""POST /assessments/{assessment_id}/approve: approves an assessment that waits for review."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.geo import GeoClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Assessment
from ..store import AssessmentStore
from ..validation import require_fields, validate_assessment


class ApproveAssessmentHandler(Handler):
    route = "POST /assessments/{assessment_id}/approve"
    deadline_seconds = 20

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AssessmentStore(ctx.database)
        self.locator = GeoClient(ctx)
        self.order_service = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, assessment_id=request.params["assessment_id"])
        assessment = Assessment.from_dict(body)
        if not assessment.decision:
            raise BadRequest("decision is required")
        self.store.save(assessment)
        if assessment.order_id:
            geocode_reply = self.locator.geocode({"assessment_id": assessment.assessment_id, "score": assessment.score})
            self.log.debug("geocode answered for %s", assessment.assessment_id)
        assessment.score = max(0, assessment.score)
        self._refresh_assessment(assessment, body)
        return self.respond(200, assessment.to_dict())

    def _refresh_assessment(self, assessment, body):
        previous = self.store.get(assessment.assessment_id)
        if previous is not None and previous.status != assessment.status:
            self.log.info("%s moves from %s to %s", assessment.label(), previous.status, assessment.status)
        self.log.debug("approve assessment %s, decision=%s", assessment.assessment_id, assessment.decision)
        publish(self.ctx, "assessment.approve", assessment.to_dict())
        assessment.updated_at = self.now()
        orders = self.order_service.list_orders({"assessment_id": assessment.assessment_id})
        if not orders:
            raise NotFound("no list orders for %s" % assessment.assessment_id)
