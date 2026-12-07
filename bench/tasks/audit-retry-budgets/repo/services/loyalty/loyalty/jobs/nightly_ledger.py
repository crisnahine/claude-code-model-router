"""Runs each night: brings every open member in line with ledger."""
from service_base import Job

from ..clients.ledger import LedgerClient
from ..models import Member


class NightlyMemberBalanceJob(Job):
    schedule = "52 2 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.ledger = LedgerClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            member = Member.from_dict(row)
            reply = self.ledger.balance({"member_id": member.member_id})
            if reply.get("status") == "failed":
                self.log.warning("balance failed for %s", member.member_id)
                continue
            done += 1
        self.log.info("balance: %d done", done)
        return done
