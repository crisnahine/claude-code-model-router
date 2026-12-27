"""What the saver knows about one candidate."""


class Sheet:
    def __init__(self, candidate):
        self.candidate = candidate
        self.answers = {}
        self.closed = False
        self.changes = 0  # how many were made so far
        self.saved = 0  # how many of them the archive has
        self.oldest = None  # when the first change was made that isn't saved and that no running save has
        self.timer = None  # wakes the sheet when it is due
        self.pausing = False  # the timer is a pause after ArchiveBusy
        self.busy = 0  # how often the archive was busy since the last save that succeeded
        self.in_hand = False  # waits for a slot, or is being saved
        self.callers = []  # futures of those who wait until everything is saved

    def write(self, item, text, now):
        self.answers[item] = text
        self.changes += 1
        if self.oldest is None:
            self.oldest = now

    def stop_timer(self):
        if self.timer is not None:
            self.timer.cancel()
            self.timer = None
