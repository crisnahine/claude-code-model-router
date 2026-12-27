"""What the saver knows about one candidate."""


class Sheet:
    def __init__(self, candidate):
        self.candidate = candidate
        self.answers = {}
        self.unsaved = False
        self.closed = False
        self.timer = None  # runs from the first change until the save
        self.task = None  # the save

    def write(self, item, text):
        self.answers[item] = text

    def stop_timer(self):
        if self.timer is not None:
            self.timer.cancel()
            self.timer = None
