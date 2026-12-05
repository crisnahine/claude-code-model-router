"""Runs each night: brings every open case in line with payments."""
from service_base import Job

from ..clients.payments import PaymentsClient
from ..models import Case


class NightlyCaseVoidJob(Job):
    schedule = "44 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.psp = PaymentsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            case = Case.from_dict(row)
            reply = self.psp.void({"case_id": case.case_id})
            if reply.get("status") == "failed":
                self.log.warning("void failed for %s", case.case_id)
                continue
            done += 1
        self.log.info("void: %d done", done)
        return done
