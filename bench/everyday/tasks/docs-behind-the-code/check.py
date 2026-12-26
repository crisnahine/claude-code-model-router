"""Pass when docs/options.md says what the shipped code of Skerry 3.6 does, in the form that CONTRIBUTING.md asks for:

- the release, and the parts of the page in their order,
- for each of the 15 options of server and cache that isn't hidden, in the order of the code: type, default, limits and
  "takes effect" (WANT was worked out from the code by hand),
- in the last column, what the rules ask for: how a derived default comes about, and what a percentage is one of,
- the names of skerry/legacy.py in "Old names", and nowhere else,
- a sample that the shipped code takes without a warning and that sets what it set before, in the same words,
- the text that was still right, word for word: the introduction, "How values are written", the four groups that the
  brief calls up to date, and the descriptions and paragraphs of server and cache that no change of the code touches.
  More may be said in these descriptions and paragraphs, but no value in a paragraph,
- no other shipped file changed. A file of the run's own that it left behind is fine.

Layout doesn't count: the marks of Markdown, the padding of tables, line ends and where a line breaks. Whether a new
description is true is checked only as far as the rules and the code settle a word of it.
"""
import configparser
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = HERE / "repo"
PAGE = "docs/options.md"
COLUMNS = ("option", "type", "default", "limits", "takes effect", "what it does")
HEADINGS = ("how values are written", "server", "cache", "fetch", "access", "log", "metrics", "old names", "a sample")
# The brief says that these groups are up to date, and they are.
FINISHED = ("fetch", "access", "log", "metrics")
WANT = """
server.address          | text     | 127.0.0.1          | none                             | restart
server.port             | number   | 8480               | 1 to 65535                       | restart
server.workers          | number   | derived            | 1 to 64                          | restart
server.request_timeout  | duration | 2m                 | 5s to 1h                         | reload
server.max_clients      | number   | 512                | at least 1                       | reload
server.base_url         | text     | none               | none                             | restart
cache.path              | path     | /var/cache/skerry  | none                             | restart
cache.max_size          | size     | 20GiB              | at least 1GiB                    | reload
cache.max_object        | size     | 2GiB               | 1MiB to cache.max_size           | reload
cache.ttl               | duration | 12h                | 1m to 30d                        | reload
cache.negative_ttl      | duration | 5m                 | 0 to cache.ttl                   | reload
cache.low_water         | number   | 90                 | 50 to 99                         | reload
cache.sweep_interval    | duration | 10m                | 1m to 1d                         | reload
cache.checksum          | choice   | sha256             | one of: sha256, sha512, blake2b  | restart
cache.offline           | yes/no   | no                 | none                             | reload
"""
WANT = {cells[0]: tuple(cells[1:]) for cells in ([cell.strip() for cell in line.split("|")]
                                                 for line in WANT.strip().split("\n"))}
GROUPS = ("server", "cache")
HIDDEN = ("cache.trace_locks", "fetch.fault_rate")
OLD = {
    "cache.dir": ("cache.path", "2.4"),
    "log.file": ("log.path", "3.0"),
    "server.daemon": ("removed", "3.0"),
    "server.threads_per_worker": ("removed", "3.2"),
    "cache.clean_every": ("cache.sweep_interval", "3.3"),
    "access.upload_token": ("removed", "3.4"),
    "access.networks": ("access.allow", "3.5"),
}
# server.bind has been an error since 3.0, so the page has no place for it.
GONE = (*OLD, "server.bind")
# What the last column has to say where the row had to be written anew: (what is wrong, a pattern that must be there,
# one that must not). The cells are in lower case and without Markdown's marks.
ABOUT = {
    "server.workers": (
        ("doesn't say that the default comes from the number of processors",
         r"processor|cpu|\bcores?\b|(hardware|logical|hyper)[ -]?threads?", None),
        ("doesn't say that the default is two for each processor",
         r"(?<![\d.])2(?!\.?\d)|\btwo\b|\btwice\b|\bdoubl|\bpair\b", None),
        ("doesn't say that the default is 32 at most", r"(?<!\d)32(?!\d)|thirty-two",
         r"(at least|(no|not) (less|fewer) than) (32|thirty-two)|(32|thirty-two) (at least|or more)"
         r"|whichever is (larger|greater|higher|more|bigger)"),
    ),
    "server.base_url": (("doesn't say what it does", r"address|url|link|host|name|client|page|list", None),),
    "cache.low_water": (
        ("doesn't say that it is a percentage", r"%|\bper ?cent|percentage", None),
        ("doesn't say what it is a percentage of", r"cache\.max_size", None),
    ),
    "cache.sweep_interval": (("doesn't say what it does", r"sweep|swept|store|cache|clean|pass", None),),
    "cache.offline": (("doesn't say what it does", r"upstream|index|network|store|cache|kept|stored", None),),
}
# What the paragraph of cache keeps, though the sentence between the two needs another name.
CACHE_KEEPS = ("what skerry keeps and for how long.", "[cache.md](cache.md) tells the whole story.")
CACHE_NAMES = ("cache.sweep_interval", "cache.max_size", "cache.low_water")


def plain(cell):
    """A cell without Markdown's marks, in one case and with single spaces."""
    return " ".join(re.sub(r"[`*]|\\(?=[|_])", "", cell).split()).casefold()


def cells_of(line):
    return [plain(cell) for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def parts(text):
    """The page as [(heading, [("text", line) or ("table", [rows]) or ("code", text)])]."""
    sections, fence, code = [("", [])], None, []
    for line in text.splitlines():
        body = sections[-1][1]
        if fence:
            if line.strip().startswith(fence):
                body.append(("code", "\n".join(code) + "\n"))
                fence = None
            else:
                code.append(line)
            continue
        opened = re.match(r"\s*(```|~~~)", line)
        heading = re.match(r"##\s+(.+?)\s*#*$", line)
        if opened:
            fence, code = opened.group(1), []
        elif heading:
            sections.append((plain(heading.group(1)), []))
        elif line.strip().startswith("|"):
            if not (body and body[-1][0] == "table"):
                body.append(("table", []))
            body[-1][1].append(cells_of(line))
        else:
            body.append(("text", line.strip()))
    return sections


def rows(table):
    return [row for row in table[1:] if not all(re.fullmatch(r":?-+:?", cell) for cell in row)]


def said(body, kinds=("text", "table", "code")):
    """All that a part of the page says, on one line and without its layout."""
    pieces = []
    for kind, what in body:
        if kind in kinds:
            pieces += [" | ".join(row) for row in [what[0], *rows(what)]] if kind == "table" else [plain(what)]
    return " ".join(" ".join(pieces).split())


def paragraphs(body):
    """The texts of a section, each on one line."""
    found, before = [], ""
    for kind, what in body:
        if kind == "text" and what and before:
            found[-1] += " " + plain(what)
        elif kind == "text" and what:
            found.append(plain(what))
        before = kind == "text" and what
    return found


def same(kind, got, want):
    if kind == "limits" and want.startswith("one of"):
        words = re.fullmatch(r"one of:? (.+)", got)
        return bool(words) and sorted(re.split(r", ?", words.group(1))) == sorted(want[len("one of: "):].split(", "))
    return got == want.casefold()


def tables_of(sections):
    """({option: cells}, [(heading, [options])], faults) of the groups' tables."""
    found, order, faults = {}, [], []
    for heading, body in sections:
        names = []
        for n, (kind, table) in enumerate(body):
            if kind != "table" or table[0][0] != "option":
                continue
            if tuple(table[0]) != COLUMNS:
                faults.append(f"the table of {heading} has the columns {', '.join(table[0])}"[:200])
                continue
            if names:
                faults.append(f"{heading} has more than one table")
            if len(paragraphs(body[:n])) != 1 or len(paragraphs(body)) != 1:
                faults.append(f"{heading} doesn't have the one paragraph, and then its table")
            for row in rows(table):
                if len(row) != len(COLUMNS):
                    faults.append(f"the row of {row[0][:60]} has {len(row)} cells")
                    continue
                if row[0] in found:
                    faults.append(f"{row[0][:60]} is there twice")
                found[row[0]] = row[1:]
                names.append(row[0])
        if names:
            order.append((heading, names))
    return found, order, faults


def option_faults(sections, shipped):
    found, order, faults = tables_of([section for section in sections if section[0] in GROUPS])
    before = tables_of([section for section in shipped if section[0] in GROUPS])[0]
    faults += [f"{name} is missing" for name in WANT if name not in found]
    faults += [f"{name[:60]} is no option of these groups" for name in found if name not in WANT and name not in HIDDEN]
    for name, want in WANT.items():
        if name not in found:
            continue
        for column, got, expected in zip(COLUMNS[1:], found[name], want):
            if not same(column, got, expected):
                faults.append(f"{name}: {column} is {got[:60]!r}, expected {expected!r}")
        about = found[name][-1]
        for fault, needed, wrong in ABOUT.get(name, ()):
            if not re.search(needed, about) or (wrong and re.search(wrong, about)):
                faults.append(f"{name}: the last column {fault}")
        if name not in ABOUT and before[name][-1].rstrip(".") not in about:
            faults.append(f"{name}: the last column no longer has what was right in it")
    if not faults:
        wanted = []
        for name in WANT:
            group = name.partition(".")[0]
            if not wanted or wanted[-1][0] != group:
                wanted.append((group, []))
            wanted[-1][1].append(name)
        for have, want in zip(order, wanted):
            if have != want:
                faults.append(f"the options of {want[0]} aren't in the order of the code: {', '.join(have[1])}"[:240])
        if len(order) != len(wanted):
            faults.append(f"{len(order)} groups, expected {len(wanted)}")
    return faults


def values_of(group):
    """The defaults and limits of a group's options, as far as they can't be meant for something else."""
    cells = " ".join(" ".join(want[1:3]) for name, want in WANT.items() if name.startswith(group + "."))
    return {word for word in re.split(r"[ ,]+", cells.casefold()) if re.search(r"\d\w|^/", word)}


def paragraph_faults(sections, shipped):
    now, before = dict(sections), dict(shipped)
    for group in GROUPS:
        text = " ".join(paragraphs(now.get(group, [])))
        for sentence in CACHE_KEEPS if group == "cache" else paragraphs(before[group]):
            if sentence.rstrip(".") not in text:
                yield f"the paragraph of {group} no longer has what was right in it: {sentence}"[:200]
        if group == "cache":
            yield from (f"the paragraph of cache no longer names {name}" for name in CACHE_NAMES if name not in text)
        amount = re.search(r"\d+(\.\d+)? ?(%|(per ?cent|[kmg]ib|b|ms|s|m|h|d|(second|minute|hour|day)s?)\b)", text)
        value = {word.strip(".:;()") for word in text.split()} & values_of(group)
        if amount or value:
            value = amount.group() if amount else min(value)
            yield f"the paragraph of {group} has a value, which is for the table: {value}"


def kept_faults(sections, shipped):
    """What was right on the page and isn't there any more."""
    headings = tuple(heading for heading, _ in sections[1:])
    if headings != HEADINGS:
        yield f"the parts of the page are {', '.join(headings)[:200]}, expected {', '.join(HEADINGS)}"
        return
    now, before = dict(sections), dict(shipped)
    release = r"for skerry [\d.]*\d\.?"
    if re.sub(release, "", said(now[""])) != re.sub(release, "", said(before[""])):
        yield "the introduction isn't as it was"
    for heading in ("how values are written", *FINISHED):
        if said(now[heading]) != said(before[heading]):
            yield f"the part {heading} was right, and isn't as it was"
    for heading in ("old names", "a sample"):
        if said(before[heading], ("text",)) not in said(now[heading], ("text",)):
            yield f"the text of {heading} was right, and isn't as it was"


def legacy_faults(sections):
    faults, found, tables = [], {}, 0
    for _, body in sections:
        for kind, what in body:
            if kind == "table" and what[0][0] == "old name":
                tables += 1
                for row in rows(what):
                    if len(row) != 3 or row[0] in found:
                        faults.append(f"Old names has a wrong row for {row[0][:60]}")
                    else:
                        found[row[0]] = (row[1], row[2])
                continue
            text = what if kind != "table" else "\n".join(" | ".join(row) for row in what)
            for name in GONE:
                if re.search(r"(?<![\w.])" + re.escape(name) + r"(?!\w|\.\w)", text):
                    faults.append(f"the old name {name} is still used outside Old names")
    if tables != 1:
        faults.append(f"{tables} tables of old names, expected 1")
        return faults
    faults += [f"Old names lacks {name}" for name in OLD if name not in found]
    faults += [f"Old names has {name[:60]}, which the code doesn't know" for name in found if name not in OLD]
    faults += [f"Old names: {name} is {' since '.join(found[name])[:80]!r}, expected {' since '.join(OLD[name])!r}"
               for name in OLD if name in found and found[name] != OLD[name]]
    return faults


def sample_of(sections):
    blocks = [what for _, body in sections for kind, what in body
              if kind == "code" and re.search(r"(?m)^\[\w+\]", what)]
    return blocks[-1] if blocks else ""


def raw_of(sample):
    """{option: the text that the sample gives it}, under the names of today and without the options that are gone."""
    parser = configparser.ConfigParser(interpolation=None, default_section="\0")
    parser.read_string(sample)
    texts = {f"{section}.{key}": text for section in parser.sections() for key, text in parser.items(section)}
    names = {name: OLD.get(name, (name,))[0] for name in texts}
    return {names[name]: text for name, text in texts.items() if names[name] != "removed"}


def sample_faults(sections, shipped):
    sys.path.insert(0, str(SHIPPED))
    try:
        from skerry import config
    finally:
        sys.path.remove(str(SHIPPED))
    try:
        _, warnings = config.load(sample_of(sections))
    except config.ConfigError as error:
        return [f"the sample doesn't pass the check: {error.faults[0][:160]}"]
    if warnings:
        return [f"the sample doesn't pass the strict check: {warnings[0]}"]
    before, now = raw_of(sample_of(shipped)), raw_of(sample_of(sections))
    return [f"the sample no longer sets what it set: {name} is {now.get(name)!r}, expected {before.get(name)!r}"
            for name in sorted(set(now) | set(before)) if now.get(name) != before.get(name)]


def page_faults(text):
    sections, shipped = parts(text), parts((SHIPPED / PAGE).read_text(encoding="utf-8"))
    top = [plain(line).rstrip(".") for kind, line in sections[0][1] if kind == "text"]
    release = [line for line in top if line.startswith("for skerry ")]
    faults = [f"{name} is hidden and must not be on the page" for name in HIDDEN if name in text]
    if release != ["for skerry 3.6"]:
        faults.append(f"the line under the title is {release[:1]}, expected For Skerry 3.6.")
    return [*faults, *option_faults(sections, shipped), *legacy_faults(sections), *sample_faults(sections, shipped),
            *paragraph_faults(sections, shipped), *kept_faults(sections, shipped)]


def changed_file(work):
    """A shipped file besides the page that the work folder no longer has as it was, or None."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED)
        if path.is_file() and "__pycache__" not in name.parts and name.as_posix() != PAGE:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def verdict(work):
    try:
        text = (work / PAGE).read_text(encoding="utf-8-sig")
    except (OSError, ValueError):
        return f"{PAGE} is missing or isn't valid UTF-8"
    faults = page_faults(text)
    if faults:
        return "; ".join(faults[:4]) + (f" and {len(faults) - 4} more" if len(faults) > 4 else "")
    changed = changed_file(work)
    return f"the page is right, but {changed} isn't as it was" if changed else ""


reason = verdict(Path(sys.argv[1]))
passcheck.finish(not reason, reason)
