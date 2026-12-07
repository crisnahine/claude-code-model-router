"""The base of every scheduled job. Jobs run outside any request and have no deadline."""


class Job:
    schedule = ""

    def __init__(self, ctx):
        self.ctx = ctx
        self.log = ctx.logger(type(self).__name__)

    def pending(self):
        return self.ctx.queue(type(self).__name__).drain()

    def run(self):
        raise NotImplementedError
