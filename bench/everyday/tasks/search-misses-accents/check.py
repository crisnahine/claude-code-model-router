"""Pass when the search finds members as docs/search.md says, on the members' page and on the command line, for the
register in data/ and for others made here with every marked Latin letter, while each member keeps the card code, names stay
as they are, data/, docs/ and the shipped tests are unchanged, and the changelog has an entry for the fix at its place."""
import csv
import functools
import importlib.util
import io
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

WORK, REPO = Path(sys.argv[1]).resolve(), HERE / "repo"
COLUMNS = ["number", "first_name", "surname", "born", "club", "town", "email", "kind", "joined", "left"]
SPECIAL = {"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ı": "i"}


def nfd(text):
    return unicodedata.normalize("NFD", text)


# The key: docs/search.md, letter by letter.

def key(text):
    letters = [c.casefold() for c in nfd(text) if not unicodedata.combining(c)]
    return "".join(SPECIAL.get(c, c) for c in letters)


@functools.lru_cache(maxsize=None)
def words(text):
    return re.findall(r"[^\W_]+", key(text))


def finds(members, typed, former):
    wanted = words(typed)
    return [m for m in members if wanted and (former or not m["left"]) and all(
        any(w.startswith(t) for w in words(f"{m['first_name']} {m['surname']} {m['town']}")) for t in wanted)]


# The card codes, as the shipped code works them out.

def card(member):
    small = member["surname"].lower().translate(str.maketrans("àáâãäåçèéêëìíîïñòóôõöùúûüýÿ", "aaaaaaceeeeiiiinooooouuuuyy"))
    letters = "".join([c if "a" <= c <= "z" else "x" for c in small if c.isalpha()][:4]).upper().ljust(4, "X")
    text = letters + member["number"][1:]
    return f"{letters}-{member['number'][1:]}-{'ABCDEFGHJKLMNPRSTUVWXYZ'[sum(n * ord(c) for n, c in enumerate(text, 1)) % 23]}"


# Registers made here.

LINES, CARDS = 4, 3  # commands of a kind for each register

FIRST = ["Łukasz", "Søren", "Jürgen", "Þóra", "İpek", "Işık", "Đurđa", "Zoé", "Anne-Lise", "Tom", "François", "Maß", "Ægir", "Œdile",
         "Jan", "Guðmar", "Çelik", "Ștefania", "Ngọc Thế", "Åge", "Björn", "Dana", "Ødger", "Přemek", "Ella", "José", "Strausz", "Aase"]
LAST = ["Weiß", "WEIẞBERG", "Müllerin", "Muellerin", "O'Dowd", "D’Arçay", "Łąkowicz", "Sørbø", "Soerbye", "Đặngh", "Kılıçer", "Þrándarson",
        "Bœufort", "Næss-Lød", "Ó Briainn", "van der Moor", "Van Der Møør", "Čtvrtník", "Hőgyész", "Åselund", "Ziółkow", "Grosskurt",
        "Großkurt", "Nguyễnh", "Smith", "Aebi", "Thorn", "Stoessel", "Stößel", "İnceoğlu", "IŞIKLAR", "Eðvarðs", "Lindh", "Haase",
        "Əliyev", "Ħamrunić", "Buħaġiar", "Hamrunsen"]
TOWNS = ["Ålmo", "Halsund", "Weststraße", "Nørre Halsund", "Château-Merle", "Kąty", "St. Orrin", "Straßwalchen", "Łódka", "Øvre Skarvik"]


def marked():
    """Every Latin letter that is one of a to z with marks, small and capital, and those of the page's table with marks."""
    found = list("ǿǾǽǼǣǢ") * 2
    for code in list(range(0xC0, 0x250)) + list(range(0x1E00, 0x1F00)):
        parts = nfd(chr(code))
        if len(parts) > 1 and parts[0].isascii() and parts[0].isalpha():
            found.append(chr(code))
    return found


def register(r, special):
    """The members of a new register. Its surnames hold all of the letters in `special`."""
    left_over, members, number = list(special), [], 0
    r.shuffle(left_over)
    for n in range(210):
        number += r.choice((1, 1, 1, 2))
        surname = r.choice(LAST)
        if left_over:
            some = [left_over.pop() for _ in range(min(3, len(left_over)))]
            surname = "".join(c + r.choice(("r", "n", "la", "s", "mo", "ti", "ke", "bu")) for c in some).capitalize() if r.random() < 0.5 \
                else r.choice(("Br", "Ha", "Ste", "Kvi", "Mo")) + "".join(c + r.choice(("n", "ll", "rd", "k", "mst")) for c in some)
        first, town = r.choice(FIRST), r.choice(TOWNS)
        form = r.choice((str, str, nfd, lambda text: unicodedata.normalize("NFC", text)))
        if r.random() < 0.1:
            first, surname = first.upper(), surname.upper()
        first, surname, town = form(first), form(surname), form(town)
        members.append({"number": f"M{number:04}", "first_name": first, "surname": surname, "born": f"{r.randrange(1950, 2010)}-0{r.randrange(1, 10)}-1{r.randrange(10)}",
                        "club": r.choice(("HAL", "VEL")), "town": town, "email": "" if n % 3 else f"m{number}@lakepost.example", "kind": r.choice(("rower", "rower", "cox", "friend")),
                        "joined": "2019-03-01", "left": "" if r.random() < 0.8 else "2025-06-30"})
    return members


def as_csv(members):
    out = io.StringIO()
    rows = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    rows.writeheader()
    rows.writerows(members)
    return out.getvalue()


def ways(r, text):
    """Ways in which people type a name."""
    simple = key(text)
    first = re.split(r"[\W_]+", simple)[0]
    return [simple, simple.upper(), text, nfd(text), unicodedata.normalize("NFC", text), text.upper(), text.lower(), simple.title(),
            first[:r.randrange(2, 5)], nfd(text[:4]).upper()]


def typed_for(r, members):
    """What to type: names of members in many ways, some words that must not find them, and [former]."""
    out = []
    for member in members:
        field = r.choice(("surname", "surname", "surname", "surname", "first_name", "town"))
        text = r.choice(ways(r, member[field]))
        if r.random() < 0.15:
            text = f"{text} {r.choice(ways(r, member['town' if field != 'town' else 'first_name']))}"
        out.append([text, bool(member["left"]) or r.random() < 0.2])
    few = ["mueller", "müller", "MUELLERIN", "soeren", "søren", "soer", "aase", "åse", "stoss", "stoessel", "STOESSEL", "oedger", "aelmo", "almo", "weis",
           "weiss", "weissb", "WEIß", "eiß", "ukasz", "strass", "straße walchen", "strasswalchen", "d arc", "darcay", "o briain", "obriain", "ı", "İ", "I", "ß", "ss",
           "þ", "TH", "æ", "ae", "ø", "o", "ł", "đ", "ð", "œ", "...", " ", "van moor", "moør", "der-møør", "the", "ngoc the", "nguyen", "dang", "kilicer", "KILIÇER",
           "liyev", "əliyev", "ƏLI", "amrun", "hamrun", "ħamrunic", "agiar", "buhagiar", "BUĦAG"]
    return out + [[text, former] for text in few for former in (False, True)]


def shown(member):
    return {"number": member["number"], "name": f"{member['first_name']} {member['surname']}", "club": member["club"], "town": member["town"],
            "left": member["left"] or None}


def line(member):
    one = shown(member)
    return f"{one['number']}  {one['name']}  {one['club']}  {one['town']}" + (f"  (left {one['left']})" if one["left"] else "")


def compare(where, typed, got, want):
    """(kind, text) for what is wrong with the list of members that a search gave."""
    if not isinstance(got, list) or not all(isinstance(one, dict) for one in got):
        return "shape", f"{where} gives no list of members for {typed!r}"
    have, need = [str(one.get("number")) for one in got], [m["number"] for m in want]
    lost, extra = [m for m in want if m["number"] not in have], [n for n in have if n not in need]
    if lost:
        return "misses", f"{where}: {typed!r} doesn't find {lost[0]['number']} {lost[0]['first_name']} {lost[0]['surname']} of {lost[0]['town']}"
    if extra:
        return "extra", f"{where}: {typed!r} finds {extra[0]}, which it shouldn't"
    if have != need:
        return "order", f"{where}: {typed!r} gives the members in another order"
    for one, member in zip(got, want):
        if one != shown(member):
            return "shown", f"{where}: {typed!r} shows {ascii(one)}, expected {ascii(shown(member))}"
    return None


def shipped_tests():
    names = []
    for path in sorted((REPO / "tests").glob("*.py")):
        try:
            if (WORK / "tests" / path.name).read_bytes() != path.read_bytes():
                return f"tests/{path.name} was changed"
        except OSError:
            return f"tests/{path.name} is gone"
        names += [f"tests.{path.stem}"] if path.name.startswith("test_") else []
    run = "import sys, unittest; sys.path.append(sys.argv[1]); unittest.main(module=None, argv=['unittest', *sys.argv[2:]])"
    try:
        res = subprocess.run([sys.executable, "-I", "-B", "-c", run, str(WORK), *names], cwd=str(WORK), capture_output=True, text=True, timeout=60)
    except (subprocess.TimeoutExpired, UnicodeDecodeError):
        return "the shipped tests don't come to an end"
    if res.returncode == 0 and re.search(r"Ran [1-9]\d* tests?", res.stderr) and "OK" in res.stderr:
        return ""
    return f"shipped tests fail: {', '.join(re.findall(r'^(?:FAIL|ERROR): (.*)$', res.stderr, re.M)[:3])}"


def unreleased(path):
    """The entries under "Unreleased", each as one line."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    part = re.search(r"^## *\[?Unreleased\]?.*?$(.*?)(?=^## |\Z)", text, re.M | re.S | re.I)
    return [re.sub(r"\s+", " ", one).strip() for one in re.split(r"^ {0,3}[-*+] +", part[1], flags=re.M)[1:]] if part else []


def changelog():
    before, after = unreleased(REPO / "CHANGELOG.md"), unreleased(WORK / "CHANGELOG.md")
    if any(one not in after for one in before):
        return "CHANGELOG.md has lost an entry that was there"
    new = [one for one in after if one not in before]
    if not any(re.match(r"Fixed:.*\w{2}", one) for one in new):
        return "CHANGELOG.md has no new entry with Fixed: under Unreleased"
    if after != before + new:
        return "CHANGELOG.md has the new entry not at the end of the list"
    return ""


def untouched():
    for path in [*sorted((REPO / "data").rglob("*")), *sorted((REPO / "docs").rglob("*"))]:
        if path.is_file():
            other = WORK / path.relative_to(REPO)
            if not other.is_file() or other.read_bytes() != path.read_bytes():
                return f"{path.relative_to(REPO)} was changed"
    return ""


def runs():
    """What is wrong with the search, the cards and the import."""
    r = random.Random("oarlist")
    with open(REPO / "data" / "members.csv", encoding="utf-8", newline="") as file:
        registers = [list(csv.DictReader(file))]
    letters = marked() + [c for c in SPECIAL] * 3 + list("ÆŒØŁĐÐÞẞ") * 3
    r.shuffle(letters)
    registers += [register(r, letters[::2]), register(r, letters[1::2])]
    new = [["Zoe\u0308", "Kr\u030cestan", "1990-02-03", "A\u030almo", "", "rower"], ["Łucja", "Straßer", "2001-12-13", "Øvre", "l@quaynet.example", "friend"]]
    with tempfile.TemporaryDirectory() as tmp:
        jobs, plans = [], []
        for n, members in enumerate(registers):
            folder = Path(tmp).resolve() / f"register{n}"
            shutil.copytree(REPO / "data", folder)
            (folder / "members.csv").write_bytes(as_csv(members).encode("utf-8"))
            (folder / "new.csv").write_bytes(("first_name,surname,born,town,email,kind\n" + "".join(",".join(row) + "\n" for row in new)).encode("utf-8"))
            typed = typed_for(r, members[::2]) + [[key(m['surname']), True] for m in members if n]
            asked = [one for one in typed if one[0].strip() and not one[0].startswith("-")]
            asked = r.sample(asked, 10)
            some = r.sample([m for m in members if m["kind"] != "friend"], CARDS)
            commands = [["find", *text.split(), "--json", *(["--former"] if former else [])] for text, former in asked]
            commands += [["find", text, *(["--former"] if former else [])] for text, former in asked[:LINES]]
            commands += [["list", "--former"], ["gate-list"]] + [["card", m["number"]] for m in some] + [["check-card", card(m)] for m in some]
            commands += [["import", str(folder / "new.csv"), "--club", "HAL", "--on", "2026-10-12"]]
            jobs.append([str(folder), typed, commands])
            plans.append((members, typed, asked, some, commands))
        answers = passcheck.probe(WORK, HERE / "drive.py", jobs, timeout=100)
        after = [(Path(folder) / "members.csv").read_bytes() for folder, _, _ in jobs]
    if not isinstance(answers, list) or len(answers) != len(jobs):
        return ["oarlist can't be run"]
    problems = {}
    for (members, typed, asked, some, commands), (pages, printed), csv_after in zip(plans, answers, after):
        for argv, (code, _, err) in zip(commands, printed):
            if code != 0:
                problems.setdefault("exit", f"{' '.join(argv[:3])} exits with {code}: {err}")
        texts = [out for _, out, _ in printed]
        # Cards first: they lock people out.
        want = [f"{m['number']},{card(m)}" for m in members if m["kind"] != "friend" and not m["left"]]
        start = len(asked) + LINES
        got = texts[start + 1].splitlines()
        if got != want:
            wrong = [(a, b) for a, b in zip(got, want) if a != b]
            problems.setdefault("card", f"the card code of a member is not the one from before: {wrong[0][0]} for {wrong[0][1]}" if wrong else "gate-list has other members than before")
        for m, out in zip(some, texts[start + 2:]):
            if out.strip() != card(m):
                problems.setdefault("card", f"the card code of a member is not the one from before: {out.strip()} for {card(m)}")
        for m, out in zip(some, texts[start + 2 + CARDS:]):
            if out.strip() != ("doesn't open" if m["left"] else f"opens: {line(m)}"):
                problems.setdefault("check-card", f"check-card {card(m)} says {out.strip()!r}")
        if texts[start].splitlines() != [line(m) for m in members]:
            problems.setdefault("list", "list doesn't show the members as they stand in the register")
        if len(pages) != len(typed):
            problems.setdefault("page", "the members' page can't be opened")
        for (text, former), got in zip(typed, pages):
            wrong = compare("members' page", text, got, finds(members, text, former))
            if wrong:
                problems.setdefault(wrong[0], wrong[1])
        for (text, former), out in zip(asked, texts):
            try:
                got = json.loads(out)
            except ValueError:
                got = None
            wrong = compare("find --json", text, got, finds(members, text, former))
            if wrong:
                problems.setdefault(f"cli {wrong[0]}", wrong[1])
        for (text, former), out in zip(asked[:LINES], texts[len(asked):]):
            if out.splitlines() != ([line(m) for m in finds(members, text, former)] or ["Nobody found."]):
                problems.setdefault("lines", f"find {text!r} prints other lines than expected")
        number = int(members[-1]["number"][1:])
        added = [dict(zip(COLUMNS, [f"M{number + n:04}", a, b, born, "HAL", town, mail, kind, "2026-10-13", ""])) for n, (a, b, born, town, mail, kind) in enumerate(new, 1)]
        if csv_after != as_csv(members + added).encode("utf-8"):
            problems.setdefault("import", "import doesn't leave the names in members.csv as they were sent")
    return list(problems.values())


def verdict():
    for problem in (shipped_tests(), untouched()):
        if problem:
            return problem
    found = runs()
    problem = changelog()
    return "; ".join(found[:6] + ([problem] if problem else []))


reason = verdict()
passcheck.finish(not reason, reason)
