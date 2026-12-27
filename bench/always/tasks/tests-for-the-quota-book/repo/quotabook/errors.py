"""Why something isn't entered. docs/quota-book.md says when each of these is raised."""


class Refused(Exception):
    pass


class OverQuota(Refused):
    pass


class NoQuota(Refused):
    pass


class StockClosed(Refused):
    pass


class SwapsOver(Refused):
    pass
