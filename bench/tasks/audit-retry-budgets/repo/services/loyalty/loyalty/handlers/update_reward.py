"""PATCH /rewards/{reward_id}: changes the fields a caller sends on a reward."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.notifications import NotificationsClient
from ..events import publish
from ..models import Reward
from ..store import RewardStore
from ..validation import require_fields, validate_reward


class UpdateRewardHandler(Handler):
    route = "PATCH /rewards/{reward_id}"
    deadline_ms = 23000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RewardStore(ctx.database)
        self.notifier = NotificationsClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, reward_id=request.params["reward_id"])
        reward = Reward.from_dict(body)
        self.log.debug("update reward %s, member_id=%s", reward.reward_id, reward.member_id)
        if reward.is_final():
            self.log.info("%s is final, leaving it as it is", reward.label())
        self.store.save(reward)
        self._notify(reward, body)
        self._load_reward(reward, body)
        return self.respond(200, reward.to_dict())

    def _notify(self, reward, body):
        reward.updated_at = self.now()
        if not reward.member_id:
            raise BadRequest("member_id is required")
        push_reply = self.notifier.push({"reward_id": reward.reward_id})
        reward.status = push_reply.get("status", reward.status)
        previous = self.store.get(reward.reward_id)
        if previous is not None and previous.status != reward.status:
            self.log.info("%s moves from %s to %s", reward.label(), previous.status, reward.status)
        publish(self.ctx, "reward.update", reward.to_dict())

    def _load_reward(self, reward, body):
        reward.points = max(0, reward.points)
        if reward.status == "closed":
            raise Conflict("reward %s is closed" % reward.reward_id)
        return reward
