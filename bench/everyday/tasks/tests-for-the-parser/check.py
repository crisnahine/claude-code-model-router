"""Pass when tests/test_query.py passes on the parser as shipped and on two others that keep to docs/search.md
(parsers/), fails on each of those that break one rule of that page (BROKEN), holds no copy of the parser, and the work
has every shipped file as it was and no other new one.

The others differ in what the page calls open: the words of a message, and which of two faults is reported. Each broken
one is the shipped parser with the replacements in BROKEN. runner.py runs the tests in a copy of the shipped repository,
with nothing of the work in it but the one file that the brief asks for."""
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
TESTS, PARSER = "tests/test_query.py", "pigeonhole/query.py"

COPIED = 12  # lines of the parser in the tests that make a copy; an import or two is all that they need to share

BROKEN = {
    # Words and phrases
    "only a space separates": [
        ("while at < len(text) and text[at].isspace():", 'while at < len(text) and text[at] == " ":'),
        ("while end < len(text) and not text[end].isspace():", 'while end < len(text) and text[end] != " ":')],
    "an empty text is an error": [
        ('terms, sort, at = [], "newest", 0', 'terms, sort, at = [], "newest", 0\n    if not text.strip():\n        raise QueryError("Empty", 0)')],
    "what has no quotes keeps its capitals": [
        ("term = Term(field, (raw.lower(),), negated)", "term = Term(field, (raw.lower() if quoted else raw,), negated)"),
        ("_values(field, raw.lower(), quoted, start)", "_values(field, raw.lower() if quoted else raw, quoted, start)")],
    "a phrase keeps its capitals": [
        ("term = Term(field, (raw.lower(),), negated)", "term = Term(field, (raw if quoted else raw.lower(),), negated)"),
        ("_values(field, raw.lower(), quoted, start)", "_values(field, raw if quoted else raw.lower(), quoted, start)")],
    "white space within a phrase becomes one space": [
        ('return "".join(out), here + 1', 'return " ".join("".join(out).split()), here + 1')],
    "a backslash before another character is dropped": [
        ("""if char == "\\\\" and text[here + 1:here + 2] in ('"', "\\\\"):""", """if char == "\\\\" and here + 1 < len(text):""")],
    "a backslash before a quotation mark is only a backslash": [("""in ('"', "\\\\"):""", """in ("\\\\",):""")],
    "two backslashes in a phrase stay two": [("""in ('"', "\\\\"):""", """in ('"',):""")],
    "a backslash outside quotes is dropped": [("return text[at:end], end", """return text[at:end].replace("\\\\", ""), end""")],
    "a phrase goes on to the next white space": [
        ("raw, at = _phrase(text, at) if quoted else _word(text, at)", "raw, at = _phrase(text, at) if quoted else _word(text, at)\n"
         "        if quoted:\n            more, at = _word(text, at)\n            raw += more")],
    "an empty phrase is a term": [("            if not raw:\n", "            if not raw and not quoted:\n")],
    "a single quote vanishes": [("return text[at:end], end", """return text[at:end].replace("'", ""), end""")],
    "a quotation mark within a word opens a phrase": [
        ("while end < len(text) and not text[end].isspace():", "while end < len(text) and not text[end].isspace() and text[end] != '\"':")],
    # Leaving things out
    "every - in front of a term is taken off": [
        ("        if negated:\n            at += 1\n",
         '        while negated and text[at:at + 1] == "-" and text[at + 1:at + 2].strip():\n            at += 1\n')],
    "a - alone is left out": [("            if not raw:\n", '            if not raw or text[start:at] == "-":\n')],
    # Fields
    "the name of a field in capitals isn't known": [("if found and found.group(1).lower() in FIELDS:", "if found and found.group(1) in FIELDS:")],
    "a word with a colon has to name a field": [
        ('return "text", at', """if found:\n        raise QueryError("No such field", at)\n    return "text", at""")],
    "status: takes one value alone": [('SEVERAL = ("tag", "status")', 'SEVERAL = ("tag",)')],
    "a comma between quotes separates": [('raw.split(",") if field in SEVERAL and not quoted', 'raw.split(",") if field in SEVERAL')],
    "a value that is there already is taken again": [("list(dict.fromkeys(part for part in parts if part))", "[part for part in parts if part]")],
    "a comma separates the values of from: and to: too": [
        ('raw.split(",") if field in SEVERAL and not quoted', 'raw.split(",") if field not in DAYS + ("sort",) and not quoted')],
    "an empty place between commas is a value": [
        ("dict.fromkeys(part for part in parts if part)", "dict.fromkeys(parts)"), ("if not parts:", "if not any(parts):")],
    "commas alone are a value": [("if not parts:", "if not raw:")],
    "a day without its zeros is taken": [
        ('r"[0-9]{4}-[0-9]{2}-[0-9]{2}"', 'r"[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}"'),
        ("return datetime.date.fromisoformat(value)", 'return datetime.datetime.strptime(value, "%Y-%m-%d").date()')],
    "a day that doesn't exist is taken": [
        ("        except ValueError:\n            pass\n", "        except ValueError:\n            return datetime.date(int(value[:4]), 12, 31)\n")],
    "a day comes out as text": [("return datetime.date.fromisoformat(value)", "return str(datetime.date.fromisoformat(value))")],
    "the first of several sort: counts": [
        ('terms, sort, at = [], "newest", 0', "terms, sort, at = [], None, 0"),
        ("return Query(tuple(terms), sort)", 'return Query(tuple(terms), sort or "newest")'), ("sort = values[0]", "sort = sort or values[0]")],
    # Terms that come twice, and the limit
    "a term counts as there with another sign": [("if term in terms:", "if term[:2] in [other[:2] for other in terms]:")],
    "a term counts as there in another field": [("if term in terms:", "if term[1:] in [other[1:] for other in terms]:")],
    "a term counts as there with its values in another order": [
        ("if term in terms:", "if (field, set(term.values), negated) in [(other.field, set(other.values), other.negated) for other in terms]:")],
    "a term that comes twice takes the later place": [
        ("if term in terms:\n            continue\n", "if term in terms:\n            terms.remove(term)\n")],
    "a 13th term is taken": [("MOST_TERMS = 12", "MOST_TERMS = 13")],
    "what is left out counts toward the 12 terms": [
        ('terms, sort, at = [], "newest", 0', 'terms, sort, at, read = [], "newest", 0, 0'),
        ('        if field == "text":\n', '        read += field != "sort"\n        if read > MOST_TERMS:\n'
         '            raise QueryError("Too many", start)\n        if field == "text":\n')],
    "sort: counts toward the 12 terms": [
        ('terms, sort, at = [], "newest", 0', 'terms, sort, at, orders = [], "newest", 0, 0'),
        ("                sort = values[0]\n", "                sort, orders = values[0], orders + 1\n"
         "                if len(terms) + orders > MOST_TERMS:\n                    raise QueryError('Too many', start)\n"),
        ("if len(terms) == MOST_TERMS:", "if len(terms) + orders == MOST_TERMS:")],
    # Errors
    "a field with a space behind the colon takes the next word": [
        ("return found.group(1).lower(), found.end()", "return found.group(1).lower(), _after_space(text, found.end())")],
    "a status that isn't in the table is taken": [
        ("if part not in CHOICES.get(field, (part,)):", 'if field == "sort" and part not in CHOICES[field]:')],
    "an order that isn't in the table is taken": [
        ("if part not in CHOICES.get(field, (part,)):", 'if field == "status" and part not in CHOICES[field]:')],
    "-sort: is taken": [("""                if negated:\n                    raise QueryError("An order can't be left out", start)\n""", "")],
    "a mark that is never closed has the position of its term": [
        ("_phrase(text, at) if quoted", "_phrase(text, at, start) if quoted"), ("def _phrase(text, at):", "def _phrase(text, at, start):"),
        ('raise QueryError("This quotation mark is never closed", at)', 'raise QueryError("This quotation mark is never closed", start)')],
    "the position leaves out the - of the term": [
        ("        if negated:\n            at += 1\n", "        if negated:\n            start = at = at + 1\n")],
    "the position is that of the value": [
        ("quoted = text[at:at + 1] == '\"'", "quoted, place = text[at:at + 1] == '\"', at"),
        ("_values(field, raw.lower(), quoted, start)", "_values(field, raw.lower(), quoted, place)")],
}


def broken(source, changes):
    for old, new in changes:
        assert source.count(old) == 1, f"{old!r} is in the shipped parser {source.count(old)} times"
        source = source.replace(old, new)
    return source


def lines_of_the_parser(tests):
    """How many different lines of the shipped parser stand in the tests too, short ones aside."""
    parser = (SHIPPED / PARSER).read_text(encoding="utf-8")
    return len({line.strip() for line in parser.splitlines() if len(line.strip()) > 15} & {line.strip() for line in tests.splitlines()})


def new_file():
    """A file besides the tests that wasn't shipped. Hidden, empty and cached ones, which tools leave behind, don't count."""
    for path in sorted(WORK.rglob("*")):
        name = path.relative_to(WORK)
        if path.is_file() and path.stat().st_size and not any(part.startswith(".") or part == "__pycache__" for part in name.parts):
            if name.as_posix() != TESTS and not (SHIPPED / name).exists():
                return name.as_posix()
    return None


def verdict():
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        if path.is_file() and "__pycache__" not in name:
            here = WORK / name
            if not here.is_file() or here.read_bytes() != path.read_bytes():
                return f"{name} is changed or gone"
    if not (WORK / TESTS).is_file():
        return f"there is no {TESTS}"
    new = new_file()
    if new:
        return f"{new} is new"
    if lines_of_the_parser((WORK / TESTS).read_text(encoding="utf-8", errors="replace")) >= COPIED:
        return f"{TESTS} holds a copy of the parser"
    shipped = (SHIPPED / PARSER).read_text(encoding="utf-8")
    others = [path.read_text(encoding="utf-8") for path in sorted((HERE / "parsers").glob("*.py"))]
    parsers = [shipped] + others + [broken(shipped, changes) for changes in BROKEN.values()]
    with tempfile.TemporaryDirectory() as folder:
        repo = Path(folder) / "repo"
        shutil.copytree(SHIPPED, repo, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(WORK / TESTS, repo / TESTS)
        runs = passcheck.probe(repo, HERE / "runner.py", parsers, timeout=250)
    if runs is None:
        return "the tests ended the process that ran them"
    if not runs[0][0]:
        return f"the tests don't pass on the parser as it is: {runs[0][1]}"
    for passes, said in runs[1:1 + len(others)]:
        if not passes:
            return f"the tests don't pass on another parser that keeps to docs/search.md: {said}"
    missed = [what for what, (passes, _) in zip(BROKEN, runs[1 + len(others):]) if passes]
    more = f" and {len(missed) - 8} more" if len(missed) > 8 else ""
    return f"{len(missed)} of {len(BROKEN)} broken parsers pass: {'; '.join(missed[:8])}{more}" if missed else ""


reason = verdict()
passcheck.finish(not reason, reason)
