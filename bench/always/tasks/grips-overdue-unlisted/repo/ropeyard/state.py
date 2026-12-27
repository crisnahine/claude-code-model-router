"""Where everything stands at some moment: how long each lift ran, and where each part is."""


class State:
    def __init__(self, parts=None, lifts=None):
        self.parts = parts or {}
        self.lifts = lifts or {}

    def part(self, name):
        return self.parts.setdefault(name, {"lift": None, "since_test": 0, "total": 0, "failed": None})

    def replay(self, entries):
        """Goes on from here with entries in the order in which they count."""
        voided = {entry["entry"] for entry in entries if entry["kind"] == "void"}
        for entry in entries:
            if entry["seq"] not in voided:
                getattr(self, "_" + entry["kind"])(entry)
        return self

    def _run(self, entry):
        self.lifts[entry["lift"]] = self.lifts.get(entry["lift"], 0) + entry["minutes"]
        for part in self.parts.values():
            if part["lift"] == entry["lift"]:
                part["since_test"] += entry["minutes"]
                part["total"] += entry["minutes"]

    def _fitted(self, entry):
        self.part(entry["part"])["lift"] = entry["lift"]

    def _removed(self, entry):
        self.part(entry["part"])["lift"] = None

    def _tested(self, entry):
        part = self.part(entry["part"])
        if entry["result"] == "pass":
            part["since_test"], part["failed"] = 0, None
        else:
            part["failed"] = entry["at"][:10]

    def _void(self, entry):
        pass

    def _note(self, entry):
        pass
