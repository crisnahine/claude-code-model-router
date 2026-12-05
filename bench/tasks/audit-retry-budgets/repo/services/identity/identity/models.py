"""The records the identity service keeps and returns."""
from dataclasses import asdict, dataclass


LOGIN_STATUSES = ('active', 'open', 'pending', 'settled')


@dataclass
class Login:
    login_id: str
    user_id: str = ""
    method: str = ""
    ip: str = ""
    status: str = "active"
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def to_dict(self):
        return asdict(self)

    def is_final(self):
        return self.status in ("closed", "archived", "failed")

    def label(self):
        return f"login {self.login_id} ({self.status})"


TOKEN_STATUSES = ('active', 'archived', 'closed', 'pending')


@dataclass
class Token:
    token_id: str
    user_id: str = ""
    scope: str = ""
    expires_at: str = ""
    status: str = "active"
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def to_dict(self):
        return asdict(self)

    def is_final(self):
        return self.status in ("closed", "archived", "failed")

    def label(self):
        return f"token {self.token_id} ({self.status})"
