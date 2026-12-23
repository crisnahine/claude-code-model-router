"""The TypeScript routing core answers every call as the Python router does, reason text included."""
from __future__ import annotations

import json
import random
import shutil
import subprocess
import unittest
from pathlib import Path

import core_cases
from support import Sandbox
from modelrouter import config as cfg

REPLAY = Path(__file__).resolve().parent / "mod" / "parity.ts"
NODE = shutil.which("node")
CASES, SETUPS = 6000, 3000


def strips_types() -> bool:
    return bool(NODE) and subprocess.run([NODE, "--experimental-strip-types", "-e", ""], capture_output=True).returncode == 0


TYPED = strips_types()


class Replayed(Sandbox):
    def replay(self, lines: list[str]) -> subprocess.CompletedProcess:
        path = self.home / "cases.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return subprocess.run([NODE, "--experimental-strip-types", str(REPLAY), str(path)], capture_output=True, encoding="utf-8")

    def cases(self, count: int, seed: int) -> list[str]:
        rng, base = random.Random(seed), cfg.load()
        return [json.dumps(core_cases.case(*core_cases.draw(rng, base))) for _ in range(count)]


@unittest.skipUnless(TYPED, "needs a node that runs TypeScript")
class Calls(Replayed):
    def test_random_calls_get_the_same_answer(self):
        done = self.replay(self.cases(CASES, 11))
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-2000:])
        self.assertIn(f"{CASES} cases, 0 differ", done.stdout)

    def test_the_replay_reports_an_answer_that_differs(self):
        line = json.loads(self.cases(1, 11)[0])
        line["want"]["reason"] += "."
        done = self.replay([json.dumps(line)])
        self.assertEqual(done.returncode, 1)
        self.assertIn("1 cases, 1 differ", done.stdout)


@unittest.skipUnless(TYPED, "needs a node that runs TypeScript")
class OverrideFiles(Replayed):
    def test_random_override_files_build_the_same_registry(self):
        lines = [json.dumps(line) for line in core_cases.configs(CASES, 12)]
        done = self.replay(lines)
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-2000:])
        self.assertIn(f"{CASES} cases, 0 differ", done.stdout)


@unittest.skipUnless(TYPED, "needs a node that runs TypeScript")
class Setups(Replayed):
    def test_random_results_leave_the_same_health_record(self):
        done = self.replay([json.dumps(line) for line in core_cases.outages(CASES, 14)])
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-2000:])
        self.assertIn(f"{CASES} cases, 0 differ", done.stdout)

    def test_random_prompts_name_the_same_model(self):
        done = self.replay([json.dumps(line) for line in core_cases.prompts(5 * CASES, 15)])
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-2000:])
        self.assertIn(f"{5 * CASES} cases, 0 differ", done.stdout)

    def test_random_settings_leave_the_same_models_usable(self):
        lines = [json.dumps(line) for line in core_cases.setups(SETUPS, 13)]
        done = self.replay(lines)
        self.assertEqual(done.returncode, 0, done.stdout[-3000:] + done.stderr[-2000:])
        self.assertIn(f"{SETUPS} cases, 0 differ", done.stdout)


if __name__ == "__main__":
    unittest.main()
