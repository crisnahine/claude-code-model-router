"""Runs each night: brings every open member in line with accounts."""
from service_base import Job

from ..clients.accounts import AccountsClient
from ..models import Member


class NightlyMemberListMembersJob(Job):
    schedule = "36 1 * * *"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.accounts = AccountsClient(ctx)

    def run(self):
        done = 0
        for row in self.pending():
            member = Member.from_dict(row)
            reply = self.accounts.list_members({"member_id": member.member_id})
            if reply.get("status") == "failed":
                self.log.warning("list_members failed for %s", member.member_id)
                continue
            done += 1
        self.log.info("list_members: %d done", done)
        return done
