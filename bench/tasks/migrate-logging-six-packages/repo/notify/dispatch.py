"""Sending notify messages through their channels."""
import legacy_log

LOG = legacy_log.get(__name__)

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
                self.log.emit(
                    "ERROR",
                    "Unknown channel message_id=%s channel=%s"
                    % (message["message_id"], message["channel"]),
                )
                failed.append(message["message_id"])
                continue
            if message["attempts"] >= self.limit:
                self.log.emit(
                    "WARN",
                    "Giving up on message message_id=%s attempts=%d"
                    % (message["message_id"], message["attempts"]),
                )
                failed.append(message["message_id"])
                continue
            sent.append(message["message_id"])
            self.log.emit(
                "DEBUG",
                f"Message sent message_id={message['message_id']} channel={message['channel']}",
            )
        self.log.emit(
            "ERROR" if failed else "INFO",
            "Delivery finished sent=%d failed=%d"
            % (len(sent), len(failed)),
        )
        return {"sent": sent, "failed": failed}


def deliver(messages, limit=3):
    """Deliver messages through a dispatcher that logs to this module's logger."""
    return Dispatcher(limit=limit).deliver(messages)
