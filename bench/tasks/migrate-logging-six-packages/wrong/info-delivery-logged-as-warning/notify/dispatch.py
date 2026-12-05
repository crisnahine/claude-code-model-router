"""Sending notify messages through their channels."""
from obs import log

LOG = log.get(__name__)

CHANNELS = ("email", "sms", "push")


class Dispatcher:
    """Sends messages through the known channels; problems are logged, never raised."""

    def __init__(self, log=None, limit=3):
        self.log = log if log is not None else LOG
        self.limit = limit

    def deliver(self, messages):
        """Send each message once; returns the ids sent and the ids that failed."""
        sent, failed = [], []
        for message in messages:
            if message["channel"] not in CHANNELS:
                self.log.error(
                    "unknown_channel",
                    message_id=message["message_id"],
                    channel=message["channel"],
                )
                failed.append(message["message_id"])
                continue
            if message["attempts"] >= self.limit:
                self.log.warning(
                    "giving_up_on_message",
                    message_id=message["message_id"],
                    attempts=message["attempts"],
                )
                failed.append(message["message_id"])
                continue
            sent.append(message["message_id"])
            self.log.debug(
                "message_sent",
                message_id=message["message_id"],
                channel=message["channel"],
            )
        self.log.log(
            "error" if failed else "warning",
            "delivery_finished",
            sent=len(sent),
            failed=len(failed),
        )
        return {"sent": sent, "failed": failed}


def deliver(messages, limit=3):
    """Deliver messages through a dispatcher that logs to this module's logger."""
    return Dispatcher(limit=limit).deliver(messages)
