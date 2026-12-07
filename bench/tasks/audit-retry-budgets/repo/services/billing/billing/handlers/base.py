"""The base of the billing handlers: shared parsing and paging."""
from service_base import Handler

from ..serializers import page


class BillingHandler(Handler):
    deadline_ms = 30000
    page_size = 50

    def paged(self, items, request):
        number = int(request.query.get("page", 1))
        return page(items, number, self.page_size)

    def caller(self, request):
        return request.headers.get("x-caller", "anonymous")
