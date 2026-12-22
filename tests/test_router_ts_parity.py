"""The constants hooks/router.ts and hooks/view.ts keep for themselves match config/models.json and the Python side."""
from __future__ import annotations

import re
import unittest

from support import PLUGIN
from modelrouter import config as cfg
from modelrouter import settings

ROUTER = PLUGIN / "hooks" / "router.ts"
VIEW = PLUGIN / "hooks" / "view.ts"


def text_of_router() -> str:
    return ROUTER.read_bytes().decode("utf-8")


def strings(source: str, name: str) -> list[str] | None:
    """The quoted strings of `const NAME ... = [ ... ]`, or None when the constant is not there."""
    found = re.search(r"^const %s\b[^=]*=\s*\[(.*?)\]" % name, source, re.M | re.S)
    return re.findall(r"'([^']*)'", found.group(1)) if found else None


def names(source: str, name: str) -> dict[str, str] | None:
    found = re.search(r"^const %s\b[^=]*=\s*\{(.*?)\}" % name, source, re.M | re.S)
    return dict(re.findall(r"(\w+):\s*'([^']*)'", found.group(1))) if found else None


def plain_name(source: str) -> str | None:
    """PLAIN_NAME as a Python pattern: the same class and length, with the `[` inside the class escaped."""
    found = re.search(r"^const PLAIN_NAME = /\^\[(.*)\](\{\d+,\d+\})\$/", source, re.M)
    return "[%s]%s" % (found.group(1).replace("\\]", "\0").replace("[", "\\[").replace("\0", "\\]"), found.group(2)) if found else None


def differences(source: str) -> list[str]:
    """What in the router's text differs from models.json, config.EFFORTS, settings.PINS and config._PLAIN_NAME."""
    base = cfg.base_config()
    models = base["models"]
    expected = {
        "TIERS": sorted(models, key=lambda name: models[name]["strength"]),
        "EFFORTS": list(cfg.EFFORTS),
        "PINS": list(settings.PINS),
        "TWINS": {twin: name for name, spec in models.items() for twin in spec.get("twins") or ()},
        "ALIASES": dict(base["aliases"]),
        "PLAIN_NAME": cfg._PLAIN_NAME.pattern,
        "UNDATED": list(cfg.DATED),
    }
    found = {"TIERS": strings(source, "TIERS"), "EFFORTS": strings(source, "EFFORTS"), "PINS": strings(source, "PINS"),
             "TWINS": names(source, "TWINS"), "ALIASES": names(source, "ALIASES"), "PLAIN_NAME": plain_name(source),
             "UNDATED": strings(source, "UNDATED")}
    return [f"{key}: router.ts has {found[key]!r}, expected {want!r}" for key, want in expected.items() if found[key] != want]


def ts_family(source: str, model: str) -> str:
    """What family() in the router's text answers for a model, with a twin matched inside the name and an alias as the whole name."""
    twins, aliases = names(source, "TWINS") or {}, names(source, "ALIASES") or {}
    tiers = strings(source, "TIERS") or []
    name = model.lower()
    whole = name.split("[")[0]
    return (next((tier for tier in tiers if tier in name), None) or next((v for k, v in twins.items() if k in name), None)
            or next((v for k, v in aliases.items() if k == whole), None) or name)


def family_source(source: str) -> str:
    found = re.search(r"^function family\b.*?^}", source, re.M | re.S)
    return found.group(0) if found else ""


class RouterTsConstants(unittest.TestCase):
    def test_every_constant_matches_the_registry_and_the_python_side(self):
        self.assertEqual(differences(text_of_router()), [])

    def mutated(self, old: str, new: str) -> list[str]:
        source = text_of_router()
        self.assertEqual(source.count(old), 1, old)
        return differences(source.replace(old, new))

    def test_a_changed_tier_order_or_name_is_found(self):
        self.assertEqual([d.split(":")[0] for d in self.mutated("['haiku', 'sonnet', 'opus', 'fable']", "['haiku', 'opus', 'sonnet', 'fable']")], ["TIERS"])
        self.assertEqual([d.split(":")[0] for d in self.mutated("'opus', 'fable']", "'opus', 'mythos']")], ["TIERS"])

    def test_a_changed_other_name_is_found(self):
        self.assertEqual([d.split(":")[0] for d in self.mutated("{ best: 'opus' }", "{ best: 'sonnet' }")], ["ALIASES"])
        self.assertEqual([d.split(":")[0] for d in self.mutated("{ mythos: 'fable' }", "{ mythos: 'opus' }")], ["TWINS"])

    def test_a_changed_effort_or_pin_is_found(self):
        self.assertEqual([d.split(":")[0] for d in self.mutated("'xhigh', 'max']", "'max', 'xhigh']")], ["EFFORTS"])
        self.assertEqual([d.split(":")[0] for d in self.mutated(", 'CLAUDE_CODE_EFFORT_LEVEL']", "]")], ["PINS"])

    def test_a_changed_undated_id_is_found(self):
        self.assertEqual([d.split(":")[0] for d in self.mutated(", 'claude-opus-4-1']", "]")], ["UNDATED"])

    def test_a_changed_plain_name_pattern_is_found(self):
        self.assertEqual([d.split(":")[0] for d in self.mutated("{1,100}$/\n// The mod", "{1,64}$/\n// The mod")], ["PLAIN_NAME"])

    def test_the_view_draws_only_the_names_the_python_side_calls_plain(self):
        view = VIEW.read_bytes().decode("utf-8")
        self.assertEqual(plain_name(view), cfg._PLAIN_NAME.pattern)
        self.assertNotEqual(plain_name(view.replace("{1,100}$/\nconst WORD", "{1,400}$/\nconst WORD")), cfg._PLAIN_NAME.pattern)

    def test_family_matches_a_twin_inside_a_name_and_an_alias_as_the_whole_name_as_the_registry_does(self):
        source = text_of_router()
        reg = cfg.load({})
        for model in ["claude-opus-5-5", "claude-fable-5-2", "claude-mythos-1", "mythos", "best", "BEST", "claude-best-x", "acme-best-v2",
                      "bestest-model", "opus[1m]", "best[1m]", "BEST[1M]", "my-gateway-llm", "claude-haiku-5-5"]:
            want = reg.family(model)
            got = ts_family(source, model)
            self.assertEqual(got if got in reg.models else None, want, model)

    def test_the_router_matches_twins_inside_a_name_and_aliases_only_whole(self):
        body = family_source(text_of_router())
        self.assertIn("name.includes(twin)", body)
        self.assertIn("alias === name.split('[')[0]", body)
        self.assertNotIn("includes(alias)", body)

    def test_a_missing_constant_is_found(self):
        self.assertEqual([d.split(":")[0] for d in differences(text_of_router().replace("const TIERS", "const TIER"))], ["TIERS"])


if __name__ == "__main__":
    unittest.main()
