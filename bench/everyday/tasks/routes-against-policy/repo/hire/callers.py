"""Who is calling."""
from hire.http import Forbidden
from hire.roles import grants


class Caller:
    """A person or a program. `customer_id` is set for customers alone, `depot_id` for people who work at a depot."""

    def __init__(self, role, user_id=None, customer_id=None, depot_id=None, name=""):
        self.role = role
        self.user_id = user_id
        self.customer_id = customer_id
        self.depot_id = depot_id
        self.name = name
        self.reads_all = False

    @property
    def signed_in(self):
        return self.role != "anonymous"

    def can(self, permission):
        return self.reads_all or grants(self.role, permission)

    def need(self, permission):
        """For handlers whose answer depends on more than the route."""
        if not self.can(permission):
            raise Forbidden(f"{self.role} lacks {permission}")

    def must_own(self, customer_id):
        """A customer goes no further with a record of somebody else. Other callers aren't tied to a customer."""
        if self.role == "customer" and customer_id != self.customer_id:
            raise Forbidden("this belongs to another customer")

    def label(self):
        return f"{self.role}:{self.user_id or '-'}"


ANONYMOUS = Caller("anonymous")
