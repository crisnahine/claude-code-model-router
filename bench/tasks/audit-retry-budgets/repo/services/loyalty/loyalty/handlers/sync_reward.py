"""POST /rewards/{reward_id}/sync: brings a reward in line with the services it depends on."""
from service_base import BadRequest, Conflict, NotFound, Handler

from ..clients.orders import OrdersClient
from ..events import publish
from ..models import Reward
from ..store import RewardStore
from ..validation import require_fields, validate_reward


class SyncRewardHandler(Handler):
    route = "POST /rewards/{reward_id}/sync"
    deadline_ms = 18000

    def __init__(self, ctx):
        super().__init__(ctx)
        self.store = RewardStore(ctx.database)
        self.orders = OrdersClient(ctx)

    def handle(self, request):
        body = dict(request.json or {}, reward_id=request.params["reward_id"])
        reward = Reward.from_dict(body)
        if reward.status == "closed":
            raise Conflict("reward %s is closed" % reward.reward_id)
        if reward.is_final():
            self.log.info("%s is final, leaving it as it is", reward.label())
        self._enrich(reward, body)
        return self.respond(200, reward.to_dict())

    def _enrich(self, reward, body):
        self.store.save(reward)
        reward.updated_at = self.now()
        self.log.debug("sync reward %s, kind=%s", reward.reward_id, reward.kind)
        previous = self.store.get(reward.reward_id)
        if previous is not None and previous.status != reward.status:
            self.log.info("%s moves from %s to %s", reward.label(), previous.status, reward.status)
        update_status_reply = self.orders.update_status({"reward_id": reward.reward_id, "kind": reward.kind})
        if not update_status_reply:
            raise NotFound("no update status for %s" % reward.reward_id)
