"""The base of the recommendations handlers: shared parsing and paging."""
from service_base import Handler

from ..serializers import page


class RecommendationsHandler(Handler):
    deadline_seconds = 60
    page_size = 50

    def paged(self, items, request):
        number = int(request.query.get("page", 1))
        return page(items, number, self.page_size)

    def caller(self, request):
        return request.headers.get("x-caller", "anonymous")
