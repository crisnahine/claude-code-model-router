"""Counts how often each module asks slug() in cairn/shared/slugs.py: puts a counter in its place before the modules are
loaded, and uses each of them once. For tools/photo_check.py it counts how much oftener that asks with a picture in the
folder than without one, since the names of the photos in data/ come from slug() too. Prints {"calls": {file: count},
"copies": [functions of the old names that do the work without it]}."""
import contextlib
import datetime
import importlib
import io
import json
import runpy
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
WORK = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(WORK))
asked = json.load(sys.stdin)
slugs = importlib.import_module("cairn.shared.slugs")
real, count = slugs.slug, [0]


def counted(*args, **named):
    count[0] += 1
    return real(*args, **named)


for name, module in list(sys.modules.items()):
    if name.split(".")[0] == "cairn":
        for key, value in list(vars(module).items()):
            if value is real:
                setattr(module, key, counted)

load = importlib.import_module("cairn.load")
DAY = datetime.date(2016, 5, 14)
TITLE = "Miller's Dale & Bl\u00e5h\u00f8"
WALK = load.Walk(number=77, title=TITLE, region="Coast", km=5.0, ascent=100, grade="easy", place="Pier", lat=54.2, lon=-2.9, tags=[TITLE],
                 published=DAY, changed=DAY, text="Out.")
USES = {"pages": ("address", WALK), "photos": ("file_name", load.Photo(77, 3, TITLE, "Per", DAY)), "tags": ("address", TITLE),
        "feed": ("entry_id", WALK)}


def calls(function, *args):
    before = count[0]
    function(*args)
    return count[0] - before


def tool(folder):
    path = WORK / "tools" / "photo_check.py"
    sys.argv = [str(path), folder, "--data", str(WORK / "data")]
    with contextlib.redirect_stdout(io.StringIO()):
        runpy.run_path(str(path), run_name="__main__")


got, copies = {}, []
for name, (function, value) in USES.items():
    module = importlib.import_module("cairn." + name)
    got[f"cairn/{name}.py"] = calls(getattr(module, function), value)
    for old, args in asked[name].items():
        if callable(getattr(module, old, None)):
            try:
                if not calls(getattr(module, old), *[TITLE, 77][:args]):
                    copies.append(f"{name}.{old}")
            except (TypeError, AttributeError):  # the name now belongs to something that takes other arguments
                pass
with tempfile.TemporaryDirectory() as pictures:
    without = calls(tool, pictures)
    (Path(pictures) / "The ford (after rain).jpg").touch()
    got["tools/photo_check.py"] = max(0, calls(tool, pictures) - without)
print(json.dumps({"calls": got, "copies": copies}))
