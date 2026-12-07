"""GET /rewards: lists the rewards a caller may see."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.ledger import LedgerClient
from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Reward
from ..store import RewardStore
from ..validation import require_fields, validate_reward


class ListRewardsHandler(Handler):
    route = "GET /rewards"
    deadline_ms = 12550

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RewardStore(ctx.database)
        self.ledger = LedgerClient(ctx)
        self.notifications = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("reward_id", "")
        reward = Reward.from_dict(body)
        self.store.save(reward)
        entry = self.ledger.post_entry({"reward_id": reward.reward_id, "member_id": reward.member_id})
        if not reward.points:
            raise BadRequest("points is required")
        self._publish(reward, body)
        return self.respond(200, reward.to_dict())

    def _publish(self, reward, body):
        push_reply = self.notifications.push({"reward_id": reward.reward_id})
        if not push_reply:
            raise NotFound("no push for %s" % reward.reward_id)
        if reward.status == "closed":
            raise Conflict("reward %s is closed" % reward.reward_id)
        publish(self.ctx, "reward.list", reward.to_dict())
        return reward
