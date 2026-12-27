import unittest

from lido.errors import ConnectTimeout, ProviderFault, ProviderRefusal, ReadTimeout
from lido.payments import retry
from lido.payments.retry import Policies, Policy
from tests.fakes import FakeClock

EAGER = Policy(retries=2, pause=0.2, factor=3.0, longest_pause=0.5, budget=100.0, fallback=False)


def failing(*errors):
    left = list(errors)

    def call():
        if left:
            raise left.pop(0)
        return "done"
    return call


class Retry(unittest.TestCase):
    def test_it_waits_longer_each_time(self):
        clock = FakeClock()
        answer = retry.run(failing(ReadTimeout("x"), ProviderFault("x")), EAGER, clock, repeatable=True)
        self.assertEqual("done", answer)
        self.assertEqual([0.2, 0.5], clock.slept)

    def test_a_refusal_is_final(self):
        clock = FakeClock()
        with self.assertRaises(ProviderRefusal):
            retry.run(failing(ProviderRefusal("x", "no")), EAGER, clock, repeatable=True)
        self.assertEqual([], clock.slept)

    def test_no_line_is_always_worth_another_try(self):
        self.assertEqual("done", retry.run(failing(ConnectTimeout("x")), EAGER, FakeClock(), repeatable=False))

    def test_a_request_that_may_have_arrived_is_not_forgotten(self):
        errors = ReadTimeout("x"), ConnectTimeout("x"), ConnectTimeout("x")
        with self.assertRaises(ReadTimeout):
            retry.run(failing(*errors), EAGER, FakeClock(), repeatable=True)


class PolicyTable(unittest.TestCase):
    def test_what_a_purpose_leaves_out_comes_from_default(self):
        default = {"retries": 1, "pause": 1.0, "factor": 2.0, "longest_pause": 9.0, "budget": 3.0, "fallback": False}
        policies = Policies({"default": default, "locker": {"pause": 0.1}})
        self.assertEqual(Policy(1, 0.1, 2.0, 9.0, 3.0, False), policies.get("locker"))
        self.assertEqual(Policy(**default), policies.get("something else"))


if __name__ == "__main__":
    unittest.main()
