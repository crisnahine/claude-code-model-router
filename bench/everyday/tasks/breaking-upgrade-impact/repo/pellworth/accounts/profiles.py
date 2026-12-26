"""What we know about a customer."""
from dataclasses import dataclass, field
from typing import List, Optional

from pellworth.infra import db
from pellworth.infra.caches import SESSIONS
from pellworth.infra.settings import HOUR


@dataclass
class Profile:
    customer_id: int
    name: str
    email: str
    postcode: str = ""
    group: str = "all"
    avoids: List[str] = field(default_factory=list)

    @property
    def area(self) -> str:
        """The first half of the postcode is what delivery goes by."""
        return self.postcode.split(" ")[0].upper()


def fetch(customer_id: int) -> Optional[Profile]:
    row = db.one("SELECT * FROM customers WHERE id = %s", customer_id)
    if row is None:
        return None
    return Profile(
        customer_id=row["id"],
        name=row["name"],
        email=row["email"],
        postcode=row.get("postcode") or "",
        group=row.get("customer_group") or "all",
        avoids=list(row.get("avoids") or []),
    )


def profile(customer_id: int) -> Optional[Profile]:
    return SESSIONS.get_or_set(f"profile:{customer_id}", lambda: fetch(customer_id), ttl=HOUR)


def rename(customer_id: int, name: str) -> None:
    name = " ".join(name.split())
    if not 1 <= len(name) <= 80:
        raise ValueError("a name has 1 to 80 characters")
    db.execute("UPDATE customers SET name = %s WHERE id = %s", name, customer_id)
    SESSIONS.delete(f"profile:{customer_id}")


def greeting(who: Optional[Profile]) -> str:
    return f"Hello, {who.name.split(' ')[0]}" if who and who.name else "Hello"
