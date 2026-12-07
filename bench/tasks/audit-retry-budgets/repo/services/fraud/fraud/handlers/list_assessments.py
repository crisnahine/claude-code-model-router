"""GET /assessments: lists the assessments a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.geo import GeoClient
from ..events import publish
from ..models import Assessment
from ..store import AssessmentStore
from ..validation import require_fields, validate_assessment


class ListAssessmentsHandler(Handler):
    route = "GET /assessments"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = AssessmentStore(ctx.database)
        self.geo = GeoClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("assessment_id", "")
        assessment = Assessment.from_dict(body)
        self.log.debug("list assessment %s, decision=%s", assessment.assessment_id, assessment.decision)
        publish(self.ctx, "assessment.list", assessment.to_dict())
        self._refresh_assessment(assessment, body)
        self._notify(assessment, body)
        return self.respond(200, assessment.to_dict())

    def _refresh_assessment(self, assessment, body):
        if assessment.is_final():
            self.log.info("%s is final, leaving it as it is", assessment.label())
        assessment.score = max(0, assessment.score)
        if not assessment.decision:
            raise BadRequest("decision is required")
        assessment.updated_at = self.now()

    def _notify(self, assessment, body):
        for item in body.get("items", []):
            self.geo.reverse_geocode({"assessment_id": assessment.assessment_id, "item": item})
        if assessment.status == "closed":
            raise Conflict("assessment %s is closed" % assessment.assessment_id)
        self.store.save(assessment)
        previous = self.store.get(assessment.assessment_id)
        if previous is not None and previous.status != assessment.status:
            self.log.info("%s moves from %s to %s", assessment.label(), previous.status, assessment.status)
