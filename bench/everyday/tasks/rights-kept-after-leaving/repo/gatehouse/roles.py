"""The three roles, and what each allows (docs/access-rules.md, section 2)."""
from typing import Iterable, Optional

from gatehouse.errors import PolicyError

ROLES = ("reader", "editor", "owner")  # each may do what the ones before it may
NEEDS = {"read": "reader", "comment": "reader", "write": "editor", "delete": "editor", "share": "owner"}


def check(role: str) -> str:
    if role not in ROLES:
        raise PolicyError(f"no such role: {role!r}")
    return role


def best(roles: Iterable[str]) -> Optional[str]:
    """The role that allows most, or None if there is none."""
    return max(roles, key=ROLES.index, default=None)


def allows(role: Optional[str], action: str) -> bool:
    if action not in NEEDS:
        raise PolicyError(f"no such action: {action!r}")
    return role is not None and ROLES.index(role) >= ROLES.index(NEEDS[action])
