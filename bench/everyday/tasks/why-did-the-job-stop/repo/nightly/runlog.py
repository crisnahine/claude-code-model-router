"""A run: its number, its lines in the log and the status it ends with."""
import datetime as dt


class Stopped(Exception):
    """The run can't go on. What went wrong is in the log already."""


def now():
    return dt.datetime.now(dt.timezone.utc)


class Run:
    def __init__(self, con, job, out, env="default", by=None):
        self.con, self.job, self.out, self.env, self.by = con, job, out, env, by
        self.status = None
        started = now()
        self.today = started.date()
        with con:
            self.number = con.execute("INSERT INTO runs (job, started_at, started_by) VALUES (?, ?, ?)",
                                      (job, started.isoformat(), by)).lastrowid

    def __enter__(self):
        self.info("started, settings: " + self.env + (f", by hand: {self.by}" if self.by else ""))
        return self

    def __exit__(self, kind, exc, trace):
        self.status = "ok" if kind is None else "failed"
        with self.con:
            self.con.execute("UPDATE runs SET status = ? WHERE number = ?", (self.status, self.number))
        self.info(f"ended, status: {self.status}")
        return kind is Stopped

    def _write(self, level, text):
        self.out.write(f"{now():%Y-%m-%d %H:%M:%S} {level:<5} [{self.number} {self.job}] {text}\n")

    def info(self, text):
        self._write("INFO", text)

    def warn(self, text):
        self._write("WARN", text)

    def error(self, text):
        self._write("ERROR", text)
