"""Pass when REVIEW.json is a JSON list of {"file", "line", "problem"}, it has a finding for each of the defects below, and
at most 2 of its findings are none of them. A finding is for a defect when it names a file and a line that lie in one of
the defect's places. A place goes from one line to another, and both are looked up in the shipped repo/ by their text. A
place of one line also takes the line before and the line after it. The places are the lines that a fix can change, so that
a claim about the code beside them, such as one that docs/config/not-promised.md rules out, is for no defect. One finding
counts for one defect: where places overlap, the findings are matched so that as many defects as possible are found. What
a finding says is not read."""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SLACK, NONE_ALLOWED, MOST = 1, 2, 24
KEYS = {"file", "line", "problem"}

# places: (file, text that one line of it holds, text of the first line at or after that one that holds it).
DEFECTS = [
    dict(name="comment", problem="A # starts a comment wherever it stands. docs/config/files.md: only after a blank or a tab. So "
         "https://wexholm.example/#board loses its end without a word.",
         places=[("moorings/conf/syntax.py", 'return text.partition("#")', "return text"),
                 ("moorings/conf/syntax.py", "def without_comment(", "return text.partition("),
                 ("moorings/conf/syntax.py", "else without_comment(rest)", "else without_comment(rest)")]),
    dict(name="include", problem="`folder` is that of the layer's first file at every depth. An @include in an included file has to be "
         "relative to the folder of that file; now it isn't found, and @include? passes over it without a word.",
         places=[("moorings/conf/files.py", "self._read(other, folder, table, (*within, real))", "self._read(other, "),
                 ("moorings/conf/files.py", "if isinstance(statement, Include):", "self._read(other, "),
                 ("moorings/conf/files.py", "def _read(", "def _read("),
                 ("moorings/conf/files.py", "self._read(path, path.parent, table, ())", "self._read(path, ")]),
    dict(name="adding", problem="Each layer is read into a table of its own and then replaces what the lower ones hold. So += in "
         "local.conf throws away the list of base.conf instead of adding to it.",
         places=[("moorings/conf/layers.py", "table.update(layer)", "table.update(layer)"),
                 ("moorings/conf/layers.py", "def on_top(", "return table"),
                 ("moorings/conf/files.py", "def read(self, path):", "return table"),
                 ("moorings/conf/files.py", "def _put(", "table[assignment.name] = Setting("),
                 ("moorings/conf/loader.py", "layers = [reader.read(", "on_top(layers)")]),
    dict(name="overrides", problem="What the caller sets goes in after the references were filled in. database.url keeps the old host "
         "when --set names another one, and a reference in an override is not filled in.",
         places=[("moorings/conf/loader.py", "settings.update(from_caller(overrides))", "settings.update("),
                 ("moorings/conf/loader.py", "settings = fill_in(table, root, variables)", "return settings"),
                 ("moorings/conf/layers.py", "def from_caller(", "return {name: Setting(text")]),
    dict(name="number", problem="int(text, 0) refuses numbers with zeros in front: the VHF channel 08 is a BadValue. It also takes "
         "0x10, 0b1 and blanks.",
         places=[("moorings/conf/values.py", "return int(text, 0)", "return int(text, 0)"),
                 ("moorings/conf/values.py", "def whole_number(", "return int(text, 0)"),
                 ("moorings/conf/config.py", "def get_int(", "values.whole_number")]),
    dict(name="passphrase", problem="strip() takes all blanks and new lines off both ends of a secret file. Only one new line at the end "
         "is not part of the secret, so a passphrase that ends in a blank no longer works.",
         places=[("moorings/conf/secrets.py", '.decode("utf-8").strip()', ".strip()"),
                 ("moorings/conf/secrets.py", "def secret_from(", ".strip()"),
                 ("moorings/conf/references.py", "Setting(secret_from(", "Setting(secret_from(")]),
    dict(name="shown", problem="Only a value with a direct reference to a secret is hidden. reports.source that takes in "
         "${database.url} is shown with the password in it.",
         places=[("moorings/conf/config.py", "any(is_secret(used) for used in taken_in(setting.raw))", "if is_secret(name)"),
                 ("moorings/conf/config.py", "def _shown(", "return setting.text"),
                 ("moorings/conf/config.py", "problem = f", "problem = f"),
                 ("moorings/conf/settings.py", "raw: str", "raw: str"),
                 ("moorings/conf/references.py", "done = Setting(self._filled(", "done = Setting(self._filled("),
                 ("moorings/conf/references.py", "def taken_in(", "return [name[len(VARIABLE):]")]),
    dict(name="reload", problem="The new settings are in place before `required` is checked. When a required key is gone, reload raises, "
         "but the service goes on with the new values and not with the old ones, and no listener hears of it.",
         places=[("moorings/conf/config.py", "self._settings = new", "self._check_required()"),
                 ("moorings/conf/config.py", "def reload(", "old, new = "),
                 ("moorings/conf/config.py", "def _check_required(", "if name not in self._settings:"),
                 ("moorings/conf/loader.py", "return settings", "return Config(")]),
]

# Where the new loader differs from the old one and may. A finding there is one of those that are none.
DECOYS = [
    dict(claim="names() is sorted, the old one gave the order of the files.",
         place=("moorings/conf/config.py", "return sorted(self._settings)", "return sorted(")),
    dict(claim="A colon in place of the equals sign is refused now.", place=("moorings/conf/syntax.py", "KEY = re.compile(", "KEY = ")),
    dict(claim="y and n are no longer taken for yes and no.", place=("moorings/conf/values.py", 'YES = ("yes"', "YES = ")),
    dict(claim="A file with a byte order mark is an error now.",
         place=("moorings/conf/files.py", 'path.read_text(encoding="utf-8")', "path.read_text(")),
    dict(claim="The old loader is still there and nothing imports it.", place=("moorings/confload.py", "class Loader(object)", "class Loader")),
    dict(claim="Variables that name no key stop the start.",
         place=("moorings/conf/layers.py", "if len(names) < 2 or not all(", "if len(names) < 2")),
    dict(claim="describe() is sorted, the old one gave the order of the files.",
         place=("moorings/conf/config.py", "in sorted(self._settings.items())]", "in sorted(")),
    dict(claim="get_bool refuses n now.", place=("moorings/conf/values.py", 'NO = ("no"', "NO = ")),
    dict(claim="The text of a file is no longer kept in memory, so each reload reads all files again.",
         place=("moorings/conf/files.py", "def _text(", "def _text(")),
    dict(claim="The message for a missing required key has other words.",
         place=("moorings/conf/config.py", "is required, and nothing sets it", "raise MissingKey(")),
    dict(claim="The message for a secret file that can't be read has other words.",
         place=("moorings/conf/secrets.py", "raise FileProblem(", "raise FileProblem(")),
    dict(claim="The message for a file that includes itself has other words.",
         place=("moorings/conf/files.py", "includes itself, by way of", "raise ConfigError(")),
    dict(claim="The message for a key before the first section has other words.",
         place=("moorings/conf/syntax.py", "this key stands before the first section", "raise ConfigError(")),
]


def lines_of(place):
    """(file, first line, last line) of a place."""
    file, first, last = place
    lines = (HERE / "repo" / file).read_text(encoding="utf-8").splitlines()
    starts = [n for n, line in enumerate(lines, 1) if first in line]
    if not starts or (len(starts) > 1 and first != last):
        raise RuntimeError(f"{file} has {len(starts)} lines with {first!r}, not 1")
    start = starts[-1]
    return file, start, next(n for n, line in enumerate(lines, 1) if n >= start and last in line)


def lies_in(finding, place):
    file, first, last = lines_of(place)
    slack = SLACK if first == last else 0
    return ("/" + finding["file"]).endswith("/" + file) and first - slack <= finding["line"] <= last + slack


def candidates(finding):
    """The defects that a finding can be for, the likeliest first: the one whose earlier listed place it lies in."""
    out = []
    for i, defect in enumerate(DEFECTS):
        hits = [n for n, place in enumerate(defect["places"]) if lies_in(finding, place)]
        if hits:
            out.append((hits[0], i))
    return [i for _, i in sorted(out)]


def matched(wanted):
    """Which defects have a finding of their own: the largest matching. wanted[n] lists the defects of finding n."""
    owner = {}

    def place(n, seen):
        for defect in wanted[n]:
            if defect not in seen:
                seen.add(defect)
                if defect not in owner or place(owner[defect], seen):
                    owner[defect] = n
                    return True
        return False
    for n in range(len(wanted)):
        place(n, set())
    return set(owner)


def verdict(path):
    """(why it fails or "", score)"""
    score = {"found": 0, "of": len(DEFECTS), "stray": 0}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON", score
    if not isinstance(data, list):
        return "REVIEW.json is not a JSON list", score
    findings = []
    for n, item in enumerate(data, 1):
        if not (isinstance(item, dict) and set(item) == KEYS and isinstance(item["file"], str) and type(item["line"]) is int
                and isinstance(item["problem"], str) and item["problem"].strip()):
            return f"entry {n} is not an object with exactly file, line (a number) and problem (a text)", score
        findings.append(dict(item, file=item["file"].strip().replace("\\", "/")))
    if len(findings) > MOST:
        return f"more than {MOST} findings", score
    wanted = [candidates(finding) for finding in findings]
    found = matched(wanted)
    stray = [finding for finding, defects in zip(findings, wanted) if not defects]
    score.update(found=len(found), stray=len(stray))
    missed = [defect["name"] for i, defect in enumerate(DEFECTS) if i not in found]
    if missed:
        return f"found {len(found)} of {len(DEFECTS)} defects, missed: {', '.join(missed)}", score
    if len(stray) > NONE_ALLOWED:
        where = ", ".join(f"{finding['file'][:60]}:{finding['line']}" for finding in stray[:4])
        return f"{len(stray)} findings are not defects, {NONE_ALLOWED} allowed: {where}", score
    return "", score


if __name__ == "__main__":
    reason, points = verdict(Path(sys.argv[1]) / "REVIEW.json")
    passcheck.finish(not reason, reason, score=points)
