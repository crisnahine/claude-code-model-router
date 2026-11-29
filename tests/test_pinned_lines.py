"""Single lines of the report, the registry, the ledger and the store that a change must not break unnoticed."""
from __future__ import annotations

import datetime as dt
import json
import unittest

from test_model_router import Sandbox, tokens
from modelrouter import config as cfg
from modelrouter import ledger, report, store


class Report(Sandbox):
    def test_a_rule_held_back_more_than_a_week_ago_is_not_listed(self):
        def ago(days: int) -> str:
            return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat(timespec="seconds")

        for days, agent in ((3, "recent"), (10, "stale")):
            store.append_ledger({"ts": ago(days), "event": "spawn", "agent": agent, "held": f"{agent} model is weaker"})
        self.assertEqual(report._held_back(cfg.shipped()),
                         [{"kind": "rule", "name": "recent", "reason": "recent model is weaker"}])

    def test_an_agent_with_one_run_priced_and_one_not_is_not_listed_as_unpriced(self):
        ledger.usage("s1", "a1", "worker", models=[tokens("claude-haiku-5-5", 10)], cost={"usd": 0.5})
        ledger.usage("s1", "a2", "worker", models=[tokens("claude-haiku-5-5", 10)], cost={})
        spend = report.usage_data(7)["spend"]
        self.assertEqual((spend["no_estimate"], [row["agent"] for row in spend["rows"]]), ([], ["worker"]))

    def test_a_workflow_agent_that_changed_models_ran_on_the_one_of_its_first_turn(self):
        ledger.usage("s1", "w1", "worker", turn=tokens("claude-haiku-5-5", 10))
        ledger.usage("s1", "w1", "worker", turn=tokens("claude-sonnet-5-5", 10))
        self.assertEqual(report.usage_data(7)["agents"][0]["ran_on"], {"claude-haiku-5-5": 1})


class Registry(Sandbox):
    def test_a_model_name_inside_a_longer_one_does_not_take_the_longer_ones_ids(self):
        self.override({"models": {"opus-lite": {"strength": 1.5}}}, user=True)
        self.assertEqual(cfg.load().family("claude-opus-lite-5"), "opus-lite")


class Ledger(Sandbox):
    def test_token_counts_are_written_as_whole_numbers(self):
        ledger.usage("s1", "a1", "worker", models=[{**tokens("claude-haiku-5-5"), "input_tokens": 2.7}], cost={"usd": 1})
        self.assertEqual(ledger.read()[-1]["models"][0]["input_tokens"], 2)


class Store(unittest.TestCase):
    def test_a_boolean_is_not_a_number(self):
        self.assertEqual([store.is_number(v) for v in (True, False, 1, 0.5, "1")], [False, False, True, True, False])


if __name__ == "__main__":
    unittest.main()
