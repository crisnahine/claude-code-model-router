import importlib.util, sys
from pathlib import Path
_spec = importlib.util.spec_from_file_location("made_helper", Path(__file__).resolve().parent.parent / "made_helper.py")
made = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(made)
space = {}
exec((made.work / "shop.py").read_text(), space)
made.done(space["price"](120) == 108 and "108" in (made.work / "tests/test_shop.py").read_text(), "no discount, or no new test")
