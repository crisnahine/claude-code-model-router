"""Runs each night: brings every open label in line with address check."""
from service_base import Job

from ..clients.address_check import AddressCheckClient
from ..models import Label


class NightlyLabelVerifyAddressJob(Job):
    schedule = "34 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.addresses = AddressCheckClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            label = Label.from_dict(row)
            reply = self.addresses.verify_address({"label_id": label.label_id})
            if reply.get("status") == "failed":
                self.log.warning("verify_address failed for %s", label.label_id)
                continue
            done += 1
        self.log.info("verify_address: %d done", done)
        return done
