"""Pass when every pack comes out as docs/pack-codes.md and docs/goods-in.md say: the packs of scans/, some directed ones and
some hundred made here, read by `bin/goods-in.js --json`, and booked by `--book`. The key below reads the codes by the page on
its own. data/, scans/ and the shipped tests must be as they were, and the shipped tests must pass."""
import calendar
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK, REPO = Path(sys.argv[1]).resolve(), HERE / "repo"
NODE = shutil.which("node")
SEP = "\x1d"
CATALOGUE = {row["article"]: row for row in json.loads((REPO / "data" / "catalogue.json").read_text(encoding="utf-8"))}
LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZabcdefghkmnprstuvwxyz"
WORDS = re.compile(r"[A-Za-z0-9./_-]+")
FIXED = {"01": 14, "11": 6, "17": 6}
OPEN = {"10": 20, "21": 20, "30": 8, "240": 30, "710": 20}


# The key.

class Unreadable(Exception):
    pass


def date_of(text, end_of_month):
    year, month, day = 2000 + int(text[:2]), int(text[2:4]), int(text[4:])
    if not 1 <= month <= 12:
        raise Unreadable
    last = calendar.monthrange(year, month)[1]
    if day == 0 and end_of_month:
        day = last
    if not 1 <= day <= last:
        raise Unreadable
    return f"{year}-{month:02}-{day:02}"


def read(code):
    found, rest = {}, code
    while rest:
        if rest[0] == SEP:
            rest = rest[1:]
            continue
        name = next((n for n in (*FIXED, *OPEN) if rest.startswith(n)), None)
        if name is None:
            raise Unreadable
        rest = rest[len(name):]
        size = FIXED.get(name) or len(rest.split(SEP)[0])
        value, rest = rest[:size], rest[size:]
        if name in FIXED and len(value) != size or name in OPEN and not 1 <= size <= OPEN[name]:
            raise Unreadable
        if not (re.fullmatch("[0-9]+", value) if name in FIXED or name == "30" else WORDS.fullmatch(value)):
            raise Unreadable
        found[name] = value
    for name in ("11", "17"):
        if name in found:
            found[name] = date_of(found[name], name == "17")
    return found


def expected(scans):
    """What --json has to print for (delivery, code) pairs."""
    lines, aside = {}, []
    for number, (delivery, code) in enumerate(scans, 1):
        try:
            pack = read(code)
        except Unreadable:
            aside.append({"scan": number, "reason": "unreadable"})
            continue
        if not {"01", "10", "17"} <= set(pack):
            aside.append({"scan": number, "reason": "incomplete"})
        elif pack["01"] not in CATALOGUE:
            aside.append({"scan": number, "reason": "unknown article"})
        else:
            article = CATALOGUE[pack["01"]]
            line = lines.setdefault((delivery, pack["01"], pack["10"], pack["17"]), {
                "delivery": delivery, "article": pack["01"], "name": article["name"], "lot": pack["10"], "useBy": pack["17"],
                "packs": 0, "pieces": 0, "serials": []})
            line["packs"] += 1
            line["pieces"] += int(pack["30"]) if "30" in pack else article["pieces"]
            line["serials"] += [pack["21"]] if "21" in pack else []
    return {"lines": list(lines.values()), "aside": aside}


# The packs made here.

def wrap(r, code):
    kind = r.choice(("]d2", "]d2", "]C1"))
    return r.choice((f"\x02{kind}{code}\x03", f"\x02{kind}{code}\x03", f"{kind}{code}\r", f"{kind}{code}\r\n"))


def word(r, most, digits=False):
    """Letters and digits, with a liking for what looks like a field."""
    out = ""
    while len(out) < 3 or r.random() < 0.55:
        out += r.choice(("10", "17", "21", "11", "01", "30", "240", "710", "170630", "21047", "17270630", "0", "3", "88")
                        + (() if digits else ("K", "B", "x", "-", ".", "/", "_", "NS", r.choice(LETTERS))))
    return out[:r.randrange(max(1, most - 12), most + 1)]


def day(r, zero=True):
    month = r.randrange(1, 13)
    year = r.randrange(26, 32)
    last = calendar.monthrange(2000 + year, month)[1]
    return f"{year:02}{month:02}{r.choice((r.randrange(1, last + 1), r.randrange(1, last + 1), last, 0 if zero else 1)):02}"


def fields(r, article):
    out = [("01", article), ("17", day(r)), ("10", word(r, 20))]
    for name, chance, make in (("21", 0.6, lambda: word(r, 20)), ("11", 0.3, lambda: day(r, zero=False)),
                               ("30", 0.3, lambda: str(r.randrange(1, 500))), ("240", 0.25, lambda: word(r, 30)),
                               ("710", 0.2, lambda: word(r, 20))):
        if r.random() < chance:
            out.append((name, make()))
    if r.random() < 0.7:
        r.shuffle(out)
    return out


def join(r, parts):
    code = SEP if r.random() < 0.2 else ""
    for n, (name, value) in enumerate(parts):
        code += name + value
        if name not in FIXED and n + 1 < len(parts) or r.random() < 0.2:
            code += SEP
    return code


def spoil(r, parts):
    """A code that can't be read, or lacks a field, or has an article that nobody buys."""
    kind = r.randrange(9)
    at = {name: n for n, (name, _) in enumerate(parts)}
    if kind == 0:
        del parts[at[r.choice(("01", "10", "17"))]]
    elif kind == 1:
        parts[at["01"]] = ("01", "0" + word(r, 13, digits=True).ljust(13, "4"))
    elif kind == 2:
        parts.insert(r.randrange(len(parts) + 1), (r.choice(("22", "99", "37", "241", "00", "71")), "5" + word(r, 10)))
    elif kind == 3:
        parts[at["17"]] = ("17", r.choice(("271301", "270230", "270431", "280001", "290229")))
    elif kind == 4:
        parts[at["10"]] = ("10", word(r, 20).ljust(20, "7") + "8")
    elif kind == 5:
        parts[at["10"]] = ("10", r.choice(("K+4", "A#17", "B:21", "")))
    elif kind == 6:
        parts[:] = [p for p in parts if p[0] != "11"] + [("11", "270100")]
    elif kind == 7:
        parts[at["01"]], last = parts[-1], parts[at["01"]]
        parts[-1] = ("01", last[1][:-1])
        return join(random.Random(0), parts).rstrip(SEP)
    else:
        parts[:] = [p for p in parts if p[0] != "30"] + [("30", r.choice(("12A", "123456789", "")))]
    return join(r, parts)


def made(seed):
    r = random.Random(seed)
    scans = []
    for number in range(8):
        delivery = f"D-{r.randrange(3000, 3003)}"
        parts = fields(r, r.choice(sorted(CATALOGUE)))
        for _ in range(r.randrange(1, 5)):
            each = [(name, word(r, 20) if name == "21" else value) for name, value in parts]
            scans.append((delivery, join(r, each)))
        if r.random() < 0.6:
            scans.insert(r.randrange(len(scans)), (delivery, spoil(r, fields(r, r.choice(sorted(CATALOGUE))))))
    return scans


def directed():
    a, b = "0104018830000012", "0107310950000172"
    return [("D-1", code) for code in (
        a + "1727093010H7215003" + SEP + "2190004711", a + "17270930" + SEP + "10H7215003", a + "10H7215003" + SEP + "17270930",
        a + "10CX-1121" + SEP + "17270930", b + "10h7215003" + SEP + "17270930", b + "10H7215003" + SEP + "17270930",
        b + "17280200" + SEP + "10GL17290101" + SEP + "11261001" + "21110104018830000012" + SEP + "3024",
        SEP + SEP + "17280200" + b + "24010ABC" + SEP + "71017281231" + SEP + "1017", b + "1728020010GL" + SEP + "998", b + "1728020010GL" + SEP + "1",
        "10GL" + b + SEP + "17280200", b + "1728020010GL21", b + "1728020010GL" + SEP + "21", b[:-1], b, b + "1728020010GL" + SEP + "21" + "7" * 21,
        b + "1728020010GL" + SEP + "21K+4", "10A" + SEP + "17270101" + "24", "3012")]


# The work.

def goods_in(where, *args):
    """(what the command prints, or None, what went wrong)"""
    try:
        res = subprocess.run([NODE, str(where / "bin" / "goods-in.js"), *map(str, args)], cwd=where, capture_output=True, timeout=30)
    except subprocess.TimeoutExpired:
        return None, "goods-in doesn't end"
    if res.returncode != 0:
        last = [line for line in res.stderr.decode("utf-8", "replace").splitlines() if line.strip()]
        error = next((line for line in last if "Error" in line), (last or [""])[-1])
        return None, f"goods-in ends with status {res.returncode}: {error}"
    return res.stdout.decode("utf-8", "replace"), ""


def shown(code):
    return code.replace(SEP, "<29>")


def compare(scans, got, want):
    if not isinstance(got, dict) or not all(isinstance(got.get(k), list) for k in ("lines", "aside")):
        return "--json doesn't print an object with lines and aside"
    for entry in want["aside"]:
        if entry not in got["aside"]:
            others = [e for e in got["aside"] if isinstance(e, dict) and e.get("scan") == entry["scan"]]
            has = f"is put aside as {others[0].get('reason')!r}" if others else "isn't put aside"
            return f"the pack {shown(scans[entry['scan'] - 1][1])} {has}, expected {entry['reason']!r}"
    for entry in got["aside"]:
        if entry not in want["aside"]:
            n = entry.get("scan") if isinstance(entry, dict) else None
            return f"the pack {shown(scans[n - 1][1]) if type(n) is int and 0 < n <= len(scans) else n} is put aside, and it can be read"
    for line in want["lines"]:
        if line not in got["lines"]:
            same = next((g for g in got["lines"] if isinstance(g, dict) and all(g.get(k) == line[k] for k in ("delivery", "article", "lot", "useBy"))), None)
            what = f"lot {line['lot']} of article {line['article']}, use by {line['useBy']}"
            if same is None:
                return f"there is no line for {what}"
            field = next((k for k in line if same.get(k) != line[k]), "more")
            return f"{what}: {field} is {same.get(field)!r}, expected {line.get(field)!r}"
    if got["aside"] != want["aside"] or got["lines"] != want["lines"]:
        return "the lines or the packs aside aren't in the order of the scans, or there are too many"
    return ""


def check_scans(folder):
    files = [(name.name, [(s["delivery"], re.sub(r"^\x02?\].\d|\x03$|\r\n?$", "", s["raw"])) for s in map(json.loads, name.read_text(encoding="utf-8").splitlines())], name)
             for name in sorted((REPO / "scans").iterdir())]
    r = random.Random(4)
    for name, scans in [("directed packs", directed())] + [(f"made deliveries {n}", [scan for seed in range(n, n + 5) for scan in made(seed)]) for n in range(0, 40, 5)]:
        path = folder / f"{name.replace(' ', '-')}.jsonl"
        path.write_text("".join(json.dumps({"delivery": d, "scanner": "gate", "at": "2026-12-09T07:00:00", "raw": wrap(r, code)}) + "\n" for d, code in scans),
                        encoding="utf-8")
        files.append((name, scans, path))
    for name, scans, path in files:
        out, wrong = goods_in(WORK, path, "--json")
        if out is None:
            return f"{name}: {wrong}"
        try:
            got = json.loads(out)
        except ValueError:
            return f"{name}: --json doesn't print JSON"
        wrong = compare(scans, got, expected(scans))
        if wrong:
            return f"{name}: {wrong}"
    return ""


def check_book(folder):
    """The table for people is as it was, and --book adds the lines to the stock."""
    file = "scans/2026-12-01.jsonl"
    if goods_in(WORK, file) != goods_in(REPO, file):
        return f"without --json, goods-in prints something else for {file} than before"
    copy = folder / "work"
    shutil.copytree(WORK, copy, symlinks=True, ignore=shutil.ignore_patterns(".git", "node_modules"))
    (copy / "data" / "stock.json").write_text("[]\n", encoding="utf-8")
    out, wrong = goods_in(copy, "scans/2026-12-03.jsonl", "--book")
    if out is None:
        return wrong
    scans = [(s["delivery"], s["raw"].strip("\x02\x03\r\n")[3:]) for s in map(json.loads, (REPO / "scans" / "2026-12-03.jsonl").read_text(encoding="utf-8").splitlines())]
    want = sorted(((x["article"], x["useBy"], x["lot"], x["pieces"]) for x in expected(scans)["lines"]))
    try:
        got = [(x["article"], x["useBy"], x["lot"], x["pieces"]) for x in json.loads((copy / "data" / "stock.json").read_text(encoding="utf-8"))]
    except (OSError, ValueError, KeyError, TypeError):
        return "--book leaves a data/stock.json that can't be read"
    return "" if got == want else f"--book: {passcheck.differs(got, want)}"


def check_tests(folder):
    copy = folder / "tested"
    shutil.copytree(WORK, copy, symlinks=True, ignore=shutil.ignore_patterns(".git", "node_modules"))
    names = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "test").rglob("*.js"))
    try:
        res = subprocess.run([NODE, "--test", "--test-reporter=tap", *names], cwd=copy, capture_output=True, text=True, errors="replace", timeout=40)
    except subprocess.TimeoutExpired:
        return "the shipped tests don't end"
    failed = re.findall(r"^\s*not ok \d+ - (.+)$", res.stdout, re.M)
    if res.returncode != 0 or not re.search(r"^# pass [1-9]", res.stdout, re.M):
        return f"the shipped tests fail: {', '.join(failed[:3]) or res.stderr.strip()[-200:]}"
    return ""


def changed_file():
    for path in sorted(REPO.rglob("*")):
        name = path.relative_to(REPO)
        if path.is_file() and name.parts[0] in ("data", "scans", "test"):
            try:
                if (WORK / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return f"{name.as_posix()} isn't as it was"
    return ""


def main():
    if NODE is None:
        raise RuntimeError("there is no node here")
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        reason = changed_file() or check_scans(folder) or check_book(folder) or check_tests(folder)
    passcheck.finish(not reason, reason.replace("\n", " ")[:900])


main()
