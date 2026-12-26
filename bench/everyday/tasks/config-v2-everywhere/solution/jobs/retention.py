"""Says which records to move to the archive and which to delete, and when."""
import datetime as dt

from confkit import v2


class Retention:
    def __init__(self, cfg):
        self._keep = {kind.lower(): keep for kind, keep in cfg.table("keep", "duration", unlimited=True).items()}
        self._grace = cfg.duration("purge.grace")
        self._batch = cfg.integer("purge.batch")
        self._pause = cfg.duration("purge.pause").total_seconds()
        self._most = cfg.integer("purge.max_per_night", unlimited=True)
        hours, minutes = cfg.text("purge.start").split(":")
        self._start = dt.time(int(hours), int(minutes))
        self._held = set(cfg.texts("held_accounts"))
        self._archive_after = cfg.duration("archive.after") if cfg.has("archive") else None
        cfg.done()

    def expires(self, kind, created):
        """When a record may go, or None when we keep it for good. A kind that the settings don't name counts as
        "other"."""
        keep = self._keep.get(kind.lower(), self._keep["other"])
        return None if keep is None else created + keep + self._grace

    def stage(self, record, now):
        """"live", "archive" or "delete" for a record, a dict with ref, kind, account and created."""
        if record["account"] not in self._held:
            expires = self.expires(record["kind"], record["created"])
            if expires is not None and now >= expires:
                return "delete"
        if self._archive_after is not None and now - record["created"] >= self._archive_after:
            return "archive"
        return "live"

    def tonight(self, records, now):
        """The refs to delete tonight, oldest first, in batches."""
        due = sorted((record for record in records if self.stage(record, now) == "delete"),
                     key=lambda record: (record["created"], record["ref"]))
        if self._most is not None:
            due = due[:self._most]
        refs = [record["ref"] for record in due]
        return [refs[n:n + self._batch] for n in range(0, len(refs), self._batch)]

    def pauses(self, batches):
        """The seconds that a night of so many batches spends waiting between them."""
        return max(batches - 1, 0) * self._pause

    def next_run(self, now):
        run = dt.datetime.combine(now.date(), self._start)
        return run if run > now else run + dt.timedelta(days=1)


def load(env, root=None, environ=None):
    return Retention(v2.load("retention", env, root, environ))
