"""Settings. docs/configuration.md lists each one with its environment variable."""
import json
import os
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class Config:
    database: str = "stallbook.db"
    # token -> (name of the caller, role); the roles are in http/auth.py
    tokens: Dict[str, Tuple[str, str]] = field(default_factory=dict)
    hold_minutes: int = 30
    refund_days: int = 7
    mail_url: Optional[str] = None
    mail_timeout_seconds: int = 20
    webhook_timeout_seconds: int = 10
    host: str = "127.0.0.1"
    port: int = 8090
    tick_seconds: int = 5


def _whole(environ, name, default, least=1):
    raw = environ.get(name, "").strip()
    if not raw:
        return default
    value = int(raw)
    if value < least:
        raise ValueError(f"{name} must be at least {least}")
    return value


def from_environment(environ=None):
    """The settings of this process. STALLBOOK_TOKENS is a JSON object: {"token": ["name", "role"]}."""
    env = os.environ if environ is None else environ
    base = Config()
    tokens = {token: (name, role) for token, (name, role) in json.loads(env.get("STALLBOOK_TOKENS", "{}")).items()}
    return Config(
        database=env.get("STALLBOOK_DB", base.database),
        tokens=tokens,
        hold_minutes=_whole(env, "STALLBOOK_HOLD_MINUTES", base.hold_minutes),
        refund_days=_whole(env, "STALLBOOK_REFUND_DAYS", base.refund_days, least=0),
        mail_url=env.get("STALLBOOK_MAIL_URL") or None,
        mail_timeout_seconds=_whole(env, "STALLBOOK_MAIL_TIMEOUT", base.mail_timeout_seconds),
        webhook_timeout_seconds=_whole(env, "STALLBOOK_WEBHOOK_TIMEOUT", base.webhook_timeout_seconds),
        host=env.get("STALLBOOK_HOST", base.host),
        port=_whole(env, "STALLBOOK_PORT", base.port),
        tick_seconds=_whole(env, "STALLBOOK_TICK_SECONDS", base.tick_seconds),
    )
