"""The loyalty service."""
from service_base import App

from .handlers.export_members import ExportMembersHandler
from .handlers.export_rewards import ExportRewardsHandler
from .handlers.list_rewards import ListRewardsHandler
from .handlers.sync_member import SyncMemberHandler
from .handlers.sync_reward import SyncRewardHandler
from .handlers.update_reward import UpdateRewardHandler

VERSION = "1.6.0"


def create_app(ctx):
    app = App("loyalty", ctx)
    app.add(ExportMembersHandler)
    app.add(ExportRewardsHandler)
    app.add(ListRewardsHandler)
    app.add(SyncMemberHandler)
    app.add(SyncRewardHandler)
    app.add(UpdateRewardHandler)
    return app
