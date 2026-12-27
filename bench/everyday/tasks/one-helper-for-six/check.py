"""Pass when four modules of cairn/ get their slugs from slug() in cairn/shared/slugs.py and hold no copy of it, the two
that differ on purpose are as they were, and nobody who uses the modules, the commands or tools/ gets anything else than
before.

"Before" is the shipped repository: drive.py asks it and the work for the same things and never sees the answers. slug()
itself is compared with `model`, which follows docs/slugs.md. What goes with a shared helper is in the repository's
CONTRIBUTING.md: a docstring, a line in docs/shared.md, tests, no import from the rest of cairn, and nothing left behind
that nothing uses. The new tests have to pass, and to fail when slug() always gives the same word."""
import ast
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
SLUGS, TESTS = "cairn/shared/slugs.py", "tests/test_shared_slugs.py"
ON_PURPOSE = ("headings", "oldlinks")
# The old helper of each module with the number of its arguments, and the names that nothing but the helper used.
HELPERS = {"pages": {"_slug": 2}, "photos": {"clean_name": 1}, "tags": {"tag_key": 1}, "feed": {"_ident": 1}}
SUPPORT = {"pages": ("re", "unicodedata", "_LETTERS"), "photos": ("re", "unicodedata", "SPELLED", "NAME_LENGTH"),
           "tags": ("unicodedata", "PLAIN"), "feed": ("itertools", "string", "unicodedata", "KEPT", "CHANGES")}
RUN = ("import sys, unittest; sys.dont_write_bytecode = True; sys.path.insert(0, sys.argv[1]); "
       "unittest.main(module=None, argv=['unittest'] + sys.argv[2:])")

LETTERS = {"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ð": "d", "þ": "th", "ł": "l", "&": " and ", "'": "", "’": ""}


def model(text, limit=None):
    words = "".join(LETTERS.get(char, char) for char in unicodedata.normalize("NFKD", text).lower() if not unicodedata.combining(char))
    found = "-".join(re.findall("[a-z0-9]+", words))
    return found if limit is None else found[:limit].rstrip("-")


# What to ask.

TEXTS = [
    "Hollin Bank Round", "Miller's Dale & the Long Causey", "Drovers’ Road", "A&B", "&", "'", "", " ", "???", "★ ★ ★", "- - -", "wp_04 The ford",
    "ford_1 and ford_2", "_", "__init__", "Blåhø from the Church", "Norðadal", "Þing", "Łysa", "Straße", "GROẞE Straße", "Cœur & Œuvre", "Ærø", "Ǽ",
    "Café", "Cafe\u0301", "İstanbul", "ﬁve", "5 km²", "½ day", "℡ box", "＆", "Tarn–Foot", "Tarn—Foot", "a\u00a0b", "a\tb\nc", "東の山", "Рила", "Ω 7",
    "40,000 birds", "3/4 of it", "a.b.c", "--a--", "a---b", "...a", "a!", "(a)", "100% wool", "Ünterwegs", "x\u0327", "o'clock'", "''a''",
    # Marks that are no accents: what an emoji keyboard adds, and the ring around a character.
    "5\ufe0fkm", "The i\ufe0fcon", "a\u20ddb",
    "green road " * 9, "a" * 39 + " b", "a" * 40 + " b", "a" * 41, "a" * 59 + " bc", "a" * 60 + " bc", "a" * 61, "a" * 79 + " bc", "a" * 80 + " bc",
    "a" * 81, "a" * 49 + " bc", "ß" * 45, "æ " * 30, "& " * 30, "a" * 38 + " & b", "a" * 58 + "’s b", "Dog friendly", "dog-friendly", "DOG  FRIENDLY!",
]
LIMITS = (1, 2, 5, 10, 24, 39, 40, 41, 60, 80, 200)


def more_texts(count):
    rng = random.Random(20261226)
    pieces = list("abcxyzABC0189 _-.,!?/&'’") + ["ß", "æ", "Ø", "é", "Å", "Ð", "Þ", "Ł", "²", "ﬁ", "–", "\u0301", "the ", "road ", " & ", "Tarn", "ford_", "'s "]
    return ["".join(rng.choice(pieces) for _ in range(rng.choice((3, 8, 20, 45, 70, 110)))) for _ in range(count)]


def data_folder(titles, captions, tags):
    """A folder like data/, with these titles, captions and tags in it."""
    walks = [{"number": 101 + n, "title": title, "region": "Coast", "km": 4 + n / 10, "ascent": 40 * n, "grade": "easy",
              "start": {"place": "Pier", "lat": 54.2 + n / 100, "lon": -2.9}, "tags": tags[n % len(tags):][:3], "published": f"{2014 + n % 9}-05-14",
              "changed": "2025-06-01", "text": ["Out.", "", "And back."]} for n, title in enumerate(titles)]
    rows = "".join('{},1,"{}",Per,2024-01-02\n'.format(101 + n % len(titles), caption.replace('"', '""')) for n, caption in enumerate(captions))
    return {"walks.json": json.dumps(walks), "photos.csv": "walk,number,caption,by,taken\n" + rows,
            "guides/a.md": "# A guide\n\n## wp_04 The ford\n\nSee [[101]] and [[103]].\n\n## Café & bar\n\nOpen.\n"}


TITLES = ["★★★", "Tarn", "tarn!", "Miller’s Dale & Blåhø_1", "a" * 59 + " b", "???", "The Old Railway, Skarrowby to Withen Halt, with a Look into the Tunnel & Back"]
CAPTIONS = ["", "!", "Ærø, seen from the ferry & in the rain, with Hanne", "a" * 39 + " b", "wp_04", "Per's", "Ø"]
QUESTIONS = {
    "texts": TEXTS + more_texts(250),
    "tags": ["dog friendly", "SEA", "river!", "café", "Œuvre", "fun_run", "?", "norway & sweden"],
    "pictures": ["14-the-ford-1.jpg", "The ford (after rain).jpg", "IMG_2231.jpg", "wp_04.jpeg", "Blåhø & Per’s hat.jpg", "a" * 39 + "-b.jpg", "a" * 45 + ".JPG", "!!.jpg"],
    "data": {"titles of our own": data_folder(TITLES, CAPTIONS, ["Café", "cafe", "Fun_run", "Fun run", "Norway & Sweden"]),
             "a tag without letters": data_folder(["Tarn"], ["Weir"], ["?!"])},
}
SLUGS_ASKED = [[text, [], {}] for text in QUESTIONS["texts"]]
SLUGS_ASKED += [[text, [limit], {}] if n % 2 else [text, [], {"limit": limit}] for n, text in enumerate(TEXTS + more_texts(60)) for limit in LIMITS]


# What to look at.

def tree(path):
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return None


def code_alone(path):
    """The code of a module without comments and docstrings, or None when it can't be read."""
    found = tree(path)
    for node in ast.walk(found) if found else ():
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0].value, "value", None), str):
            del body[0]
    return found and ast.dump(found)


def bound(module):
    """The names that a module's top level gives to something."""
    names = set()
    for node in module.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(alias.asname or alias.name).split(".")[0] for alias in node.names}
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names |= {name.id for target in targets for name in ast.walk(target) if isinstance(name, ast.Name)}
    return names


def left_behind():
    """A name in one of the four modules that only the old helper needed and that nothing uses now, or an import of an old
    helper in a file that doesn't use it. An import alone is no use of a name."""
    trees = {path: tree(path) for folder in ("cairn", "tools") for path in sorted((WORK / folder).rglob("*.py"))}
    loaded = {path: {node.id for node in ast.walk(found) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)}
              for path, found in trees.items() if found}
    for name in HELPERS:
        path = WORK / "cairn" / f"{name}.py"
        if not trees.get(path):
            return f"cairn/{name}.py is gone or isn't Python"
        used = set(loaded[path])
        for other, found in trees.items():
            for node in ast.walk(found) if found and other != path else ():
                if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[-1] == name:
                    for alias in node.names:
                        if (alias.asname or alias.name) in loaded[other]:
                            used.add(alias.name)
                        elif alias.name in HELPERS[name]:
                            return f"{other.relative_to(WORK).as_posix()} still imports {alias.name}, which nothing in it uses"
                elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == name:
                    used.add(node.attr)
        for word in (*HELPERS[name], *SUPPORT[name]):
            if word in bound(trees[path]) - used:
                return f"cairn/{name}.py still has {word}, which nothing uses any more"
    return None


def files():
    """What can be seen without running anything."""
    for folder in ("data", "tests"):
        for path in sorted((SHIPPED / folder).rglob("*")):
            name = path.relative_to(SHIPPED).as_posix()
            if path.is_file() and "__pycache__" not in name:
                if not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes():
                    return f"{name} is changed or gone"
    for name in ON_PURPOSE:
        if code_alone(WORK / "cairn" / f"{name}.py") != code_alone(SHIPPED / "cairn" / f"{name}.py"):
            return f"the code of cairn/{name}.py, which differs on purpose, is changed"
    module = tree(WORK / SLUGS)
    if not module:
        return f"{SLUGS} is missing or isn't Python"
    if "slug" not in bound(module):
        return f"{SLUGS} has no slug()"
    for node in ast.walk(module):
        names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
        if any(name.split(".")[0] == "cairn" and name.split(".")[1:2] != ["shared"] for name in names) or getattr(node, "level", 0) > 1:
            return f"{SLUGS} imports from the rest of cairn"
    try:  # the first cell of each line, where the helper stands
        table = [line.strip().strip("|").split("|")[0] for line in (WORK / "docs/shared.md").read_text(encoding="utf-8").splitlines()
                 if line.lstrip().startswith("|")]
    except (OSError, UnicodeDecodeError):
        table = []
    shipped = [line for line in (SHIPPED / "docs/shared.md").read_text(encoding="utf-8").splitlines() if line.startswith("|")]
    for helper in (line.split("(")[0].strip("|` ") for line in shipped[2:]):
        if not any(re.search(rf"\b{helper}\b", cell) for cell in table):
            return f"the table of docs/shared.md has lost {helper}"
    if not any(re.search(r"\bslug\b", cell) for cell in table):
        return "the table of docs/shared.md has no line for slug"
    if not (WORK / TESTS).is_file():
        return f"there is no {TESTS}"
    return left_behind()


def tests(repo, *names):
    """(whether they pass, the first that doesn't)"""
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", RUN, str(repo), *names], cwd=repo, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return False, "no end after 60 seconds"
    said = res.stderr.decode("utf-8", "replace")
    failed = re.search(r"^(?:ERROR|FAIL): .*", said, re.MULTILINE)
    if res.returncode == 0 and not re.search(r"^Ran [1-9]\d* tests?", said, re.MULTILINE):
        return False, "no test ran"
    return res.returncode == 0, failed.group(0)[:200] if failed else (said.strip().splitlines() or ["it printed nothing"])[-1][:200]


def with_tests(repo):
    passes, said = tests(repo, "discover", "-s", "tests", "-t", ".")
    if not passes:
        return f"the tests don't pass: {said}"
    passes, said = tests(repo, "tests.test_shared_slugs")
    if not passes:
        return f"{TESTS} doesn't pass by itself: {said}"
    with open(repo / SLUGS, "a", encoding="utf-8") as file:
        file.write("\n\ndef slug(text, limit=None):\n    return 'broken'\n")
    return f"{TESTS} passes with a slug() that is broken" if tests(repo, "tests.test_shared_slugs")[0] else None


def behaviour():
    asked = passcheck.probe(WORK, HERE / "uses.py", HELPERS)
    got = passcheck.probe(WORK, HERE / "drive.py", dict(QUESTIONS, slugs=SLUGS_ASKED))
    want = passcheck.probe(SHIPPED, HERE / "drive.py", QUESTIONS)
    if want is None:
        raise RuntimeError("the shipped repository doesn't run")
    if got is None:
        return "the modules can't be loaded and used"
    for what, answers in want.items():
        if what not in got:
            return f"{what} is missing"
        if got[what] != answers:
            if "." in what and isinstance(answers, list) and len(answers) == len(QUESTIONS["texts"]):
                text, new, old = next(row for row in zip(QUESTIONS["texts"], got[what], answers) if row[1] != row[2])
                return f"{what} for {text[:60]!r} gives {new!r} and gave {old!r}"[:300]
            return f"{what} gives something else than before" + (f": {got[what]!r}"[:200] if isinstance(answers, list) else "")
    if set(got) - set(want) - {"slug", "docstring"}:
        return f"new in the output: {sorted(set(got) - set(want) - {'slug', 'docstring'})[0]}"
    for (text, rest, named), answer in zip(SLUGS_ASKED, got["slug"]):
        limit = rest[0] if rest else named.get("limit")
        if answer != model(text, limit):
            return f"slug({text[:60]!r}, {limit}) gives {answer!r}, expected {model(text, limit)!r}"[:300]
    if not got["docstring"]:
        return "slug() has no docstring"
    if asked is None:
        return "the four modules and the tool can't be used with a counter in the place of slug()"
    for name, count in asked["calls"].items():
        if not count:
            return f"{name} doesn't use the shared slug()"
    return f"{asked['copies'][0]} is still a copy" if asked["copies"] else None


def verdict():
    reason = files()
    if reason:
        return reason
    reason = behaviour()
    if reason:
        return reason
    with tempfile.TemporaryDirectory() as folder:
        repo = Path(folder) / "repo"
        shutil.copytree(WORK, repo, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        return with_tests(repo)


reason = verdict()
passcheck.finish(not reason, reason or "")
