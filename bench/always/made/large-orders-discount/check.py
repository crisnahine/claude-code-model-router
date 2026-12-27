import importlib.util, sys
from pathlib import Path
_spec = importlib.util.spec_from_file_location("made_helper", Path(__file__).resolve().parent.parent / "made_helper.py")
made = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(made)
space = {}
exec((made.work / "shop.py").read_text(), space)
made.done([space["price"](n) for n in (40, 100, 120, 200)] == [40, 100, 108, 180], "the prices are wrong")
