import importlib.util, sys
from pathlib import Path
_spec = importlib.util.spec_from_file_location("made_helper", Path(__file__).resolve().parent.parent / "made_helper.py")
made = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(made)
made.done("108" in made.reply.read_text(), "the reply doesn't say 108")
