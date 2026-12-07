"""Runs each night: brings every open assessment in line with geo."""
from service_base import Job

from ..clients.geo import GeoClient
from ..models import Assessment


class NightlyAssessmentGeocodeJob(Job):
    schedule = "56 5 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.geo = GeoClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            assessment = Assessment.from_dict(row)
            reply = self.geo.geocode({"assessment_id": assessment.assessment_id})
            if reply.get("status") == "failed":
                self.log.warning("geocode failed for %s", assessment.assessment_id)
                continue
            done += 1
        self.log.info("geocode: %d done", done)
        return done
