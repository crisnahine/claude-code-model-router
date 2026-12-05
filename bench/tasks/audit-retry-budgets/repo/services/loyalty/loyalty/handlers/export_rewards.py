"""POST /rewards/export: exports rewards for a date range."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.notifications import NotificationsClient
from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Reward
from ..store import RewardStore
from ..validation import require_fields, validate_reward


class ExportRewardsHandler(Handler):
    route = "POST /rewards/export"
    deadline_ms = 23000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RewardStore(ctx.database)
        self.notifications = NotificationsClient(ctx)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.query)
        body.setdefault("reward_id", "")
        reward = Reward.from_dict(body)
        publish(self.ctx, "reward.export", reward.to_dict())
        if reward.is_final():
            self.log.info("%s is final, leaving it as it is", reward.label())
        reward.points = max(0, reward.points)
        if reward.status == "closed":
            raise Conflict("reward %s is closed" % reward.reward_id)
        for item in body.get("items", []):
            self.notifications.push({"reward_id": reward.reward_id, "item": item})
        self._refresh_reward(reward, body)
        return self.respond(202, reward.to_dict())

    def _refresh_reward(self, reward, body):
        for item in body.get("items", []):
            self.orders.get_order({"reward_id": reward.reward_id, "item": item})
        self.store.save(reward)
        previous = self.store.get(reward.reward_id)
        if previous is not None and previous.status != reward.status:
            self.log.info("%s moves from %s to %s", reward.label(), previous.status, reward.status)
        if not reward.member_id:
            raise BadRequest("member_id is required")
        return reward
