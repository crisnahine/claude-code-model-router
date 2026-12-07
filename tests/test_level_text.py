"""The route table and the architect's step 6 name each level's model and effort as config/models.json does."""
from __future__ import annotations

import re
import unittest

from support import PLUGIN, Level, cfg, ladder

MODEL = r"(haiku|sonnet|opus|fable)"
EFFORT = r"(low|medium|high|xhigh|max)"


def level_pair(level: Level) -> tuple[str, str]:
    config = cfg.shipped()
    return ladder.model_for(config, level), ladder.effort(config, level)


class LevelText(unittest.TestCase):
    LEVELS = [level_pair(level) for level in (Level.lookup, Level.standard, Level.complex)]

    def test_the_route_table_names_each_level_model_and_effort(self):
        text = (PLUGIN / "skills" / "route" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(rf"\| `{MODEL}` \| `{EFFORT}` \|", text), self.LEVELS)

    def test_the_architect_step_names_each_level_model_and_effort(self):
        text = (PLUGIN / "agents" / "architect.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(rf"`{MODEL}` at `{EFFORT}`", text), self.LEVELS)


if __name__ == "__main__":
    unittest.main()
