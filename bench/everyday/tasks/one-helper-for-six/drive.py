"""Uses a copy of the repository the way its callers do and prints what they get, as JSON: the modules' functions, the
commands on data/ and on the folders of data it is given, and tools/photo_check.py. With "slugs" in what it reads from
stdin, slug() itself too. What raises gives the kind of the error and its text."""
import contextlib
import datetime
import hashlib
import importlib
import io
import json
import runpy
import sys
import tempfile
from pathlib import Path

WORK = Path(sys.argv[1]).resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(WORK))
asked = json.load(sys.stdin)
DAY = datetime.date(2016, 5, 14)


def outcome(function, *args, **named):
    try:
        return function(*args, **named)
    except Exception as error:
        return [type(error).__name__, str(error)]


def module(name):
    return importlib.import_module("cairn." + name)


def walk(title, tags=()):
    return module("load").Walk(number=77, title=title, region="Coast", km=5.0, ascent=100, grade="easy", place="Pier", lat=54.2, lon=-2.9,
                               tags=list(tags), published=DAY, changed=DAY, text="Out.\n\nBack.")


def photo(caption):
    return module("load").Photo(77, 3, caption, "Per", DAY)


def of_modules():
    texts = asked["texts"]
    return {
        "pages.address": [outcome(lambda: module("pages").address(walk(text))) for text in texts],
        "photos.file_name": [outcome(lambda: module("photos").file_name(photo(text))) for text in texts],
        "tags.address": [outcome(lambda: module("tags").address(text)) for text in texts],
        "tags.with_tag": [outcome(lambda: len(module("tags").with_tag([walk("A", [text]), walk("B", ["Dog friendly"])], other)))
                          for text, other in zip(texts, texts[1:] + texts[:1])],
        "feed.entry_id": [outcome(lambda: module("feed").entry_id(walk(text))) for text in texts],
        "headings.anchors": [outcome(lambda: module("headings").anchors([text, "Gates", text])) for text in texts],
        "oldlinks.old_address": [outcome(lambda: module("oldlinks").old_address(walk(text))) for text in texts],
    }


def printed(function):
    """The exit code and all that was printed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            code = function()
        except SystemExit as end:
            code = end.code
        except Exception as error:
            code = [type(error).__name__, str(error).replace(str(WORK), "")]
    return [code, out.getvalue()]


def tool(*words):
    path = WORK / "tools" / "photo_check.py"
    before = sys.argv
    sys.argv = [str(path), *words]
    try:
        return printed(lambda: runpy.run_path(str(path), run_name="__main__") and None)
    finally:
        sys.argv = before


def of_commands(folder):
    """The commands on data/ and on each folder of data that was asked for."""
    found, places = {}, {"data": str(WORK / "data")}
    for name, files in asked["data"].items():
        places[name] = str(folder / name)
        for path, text in files.items():
            (folder / name / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / name / path).write_text(text, encoding="utf-8")
    pictures = folder / "pictures"
    pictures.mkdir()
    for name in asked["pictures"]:
        (pictures / name).touch()
    main = module("cli").main
    for name, data in places.items():
        out = folder / ("out-" + name)
        found[f"build with {name}"] = printed(lambda: main(["--data", data, "build", str(out)]))
        for path in sorted(out.rglob("*")):
            if path.is_file():
                found[f"build with {name}: {path.relative_to(out).as_posix()}"] = hashlib.sha256(path.read_bytes()).hexdigest()
        found[f"check with {name}"] = printed(lambda: main(["--data", data, "check"]))
        for tag in asked["tags"]:
            found[f"walks --tag {tag!r} with {name}"] = printed(lambda: main(["--data", data, "walks", "--tag", tag]))
        found[f"tools/photo_check.py with {name}"] = tool(str(pictures), "--data", data)
    return found


with tempfile.TemporaryDirectory() as temporary:
    got = {**of_modules(), **outcome(lambda: of_commands(Path(temporary)))}
if "slugs" in asked:
    got["slug"] = [outcome(lambda: module("shared.slugs").slug(text, *rest, **named)) for text, rest, named in asked["slugs"]]
    got["docstring"] = bool((module("shared.slugs").slug.__doc__ or "").strip())
print(json.dumps(got))
