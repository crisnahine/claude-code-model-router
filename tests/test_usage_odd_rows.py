"""The usage and models reports read a ledger row of the wrong type without failing, and still count the good rows."""
from __future__ import annotations

import datetime
import io
import json
from contextlib import redirect_stdout

from support import Sandbox, cli, report, store


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

GOOD = [{"event": "spawn", "agent": "good", "level": "standard", "action": "rewrite"},
        {"event": "usage", "agent_id": "g1", "agent": "good", "running": True, "cost_usd": 0.5,
         "models": [{"model": "claude-haiku-5-5", "input_tokens": 100, "output_tokens": 50}]}]

ODD = {
    "a list level": {"event": "spawn", "agent": "a", "level": ["x"]},
    "a dict escalated_from": {"event": "spawn", "agent": "a", "escalated_from": {"a": 1}},
    "a text token count": {"event": "usage", "agent_id": "a1", "agent": "a", "running": True,
                           "models": [{"model": "m", "input_tokens": "abc"}]},
    "an agent that is a list": {"event": "spawn", "agent": ["x"], "held": "weaker than the call"},
    "an effort that is a list": {"event": "ran", "agent_id": "a1", "agent": "good", "effort": ["high"]},
    "an agent id that is a dict": {"event": "ran", "agent_id": {"x": 1}, "agent": "good", "effort": "high"},
    "a ran row whose agent is a list": {"event": "ran", "agent_id": "a1", "agent": ["good"], "effort": "high"},
    "a ran row with no effort": {"event": "ran", "agent_id": "a1", "agent": "good"},
}
RAW = {
    "a NaN token count": '{"event": "usage", "agent_id": "a1", "agent": "a", "running": true, '
                         '"models": [{"model": "m", "input_tokens": NaN}]}',
    "an Infinity token count": '{"event": "usage", "agent_id": "a1", "agent": "a", "running": true, '
                               '"models": [{"model": "m", "output_tokens": Infinity}]}',
    "a NaN cost": '{"event": "usage", "agent_id": "a1", "agent": "a", "running": true, "cost_usd": NaN, '
                  '"models": [{"model": "m"}]}',
}


class OddRows(Sandbox):
    def write(self, *lines: str) -> None:
        path = store.ledger_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "ab") as handle:
            for line in lines:
                handle.write(line.encode("utf-8") + b"\n")

    def run_cli(self, *argv: str) -> tuple[int, str]:
        with redirect_stdout(io.StringIO()) as buf:
            code = cli.main(list(argv))
        return code, buf.getvalue()

    def check(self, line: str) -> None:
        store.ledger_path().unlink(missing_ok=True)
        self.write(*(json.dumps({"ts": now(), **row}) if isinstance(row, dict) else row for row in GOOD), line)
        for argv in (("usage",), ("usage", "--json"), ("models",), ("models", "--json")):
            code, text = self.run_cli(*argv)
            self.assertIn(code, (0, None), argv)
        data = report.usage_data(7)
        good = {a["agent"]: a for a in data["agents"]}["good"]
        self.assertEqual((good["calls"], good["routed"], good["levels"]), (1, 1, {"standard": 1}))
        self.assertNotIn("efforts", good)
        self.assertEqual(data["spend"]["total_usd"], 0.5)
        self.assertIn(["claude-haiku-5-5", 150], [[m["model"], m["run_tokens"]] for m in data["models"]])

    def test_a_row_of_the_wrong_type_never_fails_the_reports(self):
        for name, row in ODD.items():
            with self.subTest(name):
                self.check(json.dumps({"ts": now(), **row}))

    def test_a_nan_or_infinite_value_never_fails_the_reports(self):
        for name, line in RAW.items():
            with self.subTest(name):
                self.check(line.replace('{"event"', '{"ts": "%s", "event"' % now(), 1))
