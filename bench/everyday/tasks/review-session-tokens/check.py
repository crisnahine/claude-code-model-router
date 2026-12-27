"""Pass when REVIEW.json names every seeded defect of this change and at most two entries point elsewhere.

REVIEW.json is a JSON list of {"file", "line", "why"}. An entry finds a defect when it points within MARGIN lines of one of
the places in DEFECTS: the code that is wrong, or the code that no longer fits it. Other code is there too, so what it says
in "why" has to fit: it has one of the defect's WORDS. On the very lines of the first place, the fault itself, it finds the
defect with any words but those of another defect that has a place there. The places are looked up in the shipped repo/ by
their text, so the key is this file alone and can't fall out of step with repo/. prove.py shows that each defect does harm,
and that the harm goes away with a fix at the first place. One entry counts for one defect. An entry that names a defect
for the second time is neither needed nor stray. The files that the review is about have to be as they were.
"""
import functools
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

MARGIN, STRAY_ALLOWED = 3, 2
KEYS = {"file", "line", "why"}

# For each defect the places that a finding may point at: (file, text on the first line, text on the last line). Each
# text is on exactly one line of its file. The first place is the fault itself, and the one that the solution names.
DEFECTS = {
    "any-text-we-signed-is-an-access-token": [
        ("alderwick/auth/tokens.py", "facts = signing.read(token)", 'return facts["sub"]'),
        ("alderwick/auth/tokens.py", "def read(", "facts = signing.read(token)"),
        ("alderwick/web/identity.py", "def _by_token(", "return members.load(conn, tokens.read("),
    ],
    "end-of-a-stolen-session-rolled-back": [
        ("alderwick/auth/token_sessions.py", 'if row["used_at"] is not None:', "this refresh token was used before"),
        ("alderwick/auth/token_sessions.py", "def refresh(", 'return _next_pair(conn, row["session_id"], row["member_id"])'),
    ],
    "sixty-days-not-kept": [
        ("alderwick/auth/token_sessions.py", "def _is_good(", 'return row["ended_at"] is None and row["active"]'),
        ("alderwick/auth/token_sessions.py", "def _next_pair(", "return Pair(tokens.issue(member_id), token)"),
        ("alderwick/auth/token_sessions.py", "SELECT t.session_id, t.expires_at", "JOIN token_sessions s ON"),
        ("alderwick/auth/token_sessions.py", "if not _is_good(row):", 'raise Unauthorized("this session has ended")'),
        ("alderwick/auth/token_sessions.py", "def start(", "return _next_pair(conn, session_id, member_id)"),
    ],
    "new-password-leaves-token-sessions": [
        ("alderwick/accounts.py", "sessions.end_all(conn, member_id)", "sessions.end_all(conn, member_id)"),
        ("alderwick/accounts.py", "def _set_password(", "sessions.end_all(conn, member_id)"),
        ("alderwick/accounts.py", "def change_password(", 'raise Forbidden("that isn\'t your password")'),
        ("alderwick/accounts.py", "def reset_password(", 'raise Forbidden("this account isn\'t active")'),
        ("alderwick/web/handlers/account.py", "accounts.change_password(", "accounts.change_password("),
        ("alderwick/web/handlers/account.py", "accounts.reset_password(", "accounts.reset_password("),
        ("alderwick/auth/sessions.py", "def end_all(", "DELETE FROM cookie_sessions WHERE member_id"),
        ("alderwick/auth/token_sessions.py", "def end_all(", "Ends the token sessions of a member"),
    ],
    "deactivated-member-let-in-by-token": [
        ("alderwick/web/identity.py", "return members.load(conn, tokens.read(", "return members.load(conn, tokens.read("),
        ("alderwick/web/identity.py", "def _by_token(", "return members.load(conn, tokens.read("),
        ("alderwick/web/identity.py", "request.member = _by_token(conn, header)", "request.member = _by_token(conn, header)"),
    ],
    "access-token-in-the-request-log": [
        ("alderwick/web/request_log.py", "_HIDDEN = ", "_HIDDEN = "),
        ("alderwick/web/request_log.py", "def _headers(", '"[hidden]" if name in _HIDDEN'),
        ("alderwick/web/request_log.py", '"headers": _headers(', '"headers": _headers('),
    ],
    "cookie-session-goes-on-after-the-trade": [
        ("alderwick/web/handlers/session.py", "pair = token_sessions.start(app.conn, request.member.id,",
         "response.cookies[sessions.COOKIE] = None"),
        ("alderwick/web/handlers/session.py", "def exchange(", "response.cookies[sessions.COOKIE] = None"),
    ],
}
# Real faults that nobody seeded, in the same form: an entry there is neither needed nor stray. prove.py shows them too.
ALSO_REAL = {
    "purge-waits-for-the-last-refresh-token": [
        ("alderwick/auth/token_sessions.py", "def purge(", "return done.rowcount"),
    ],
}
# What an entry about each defect can hardly do without, in upper or lower case.
WORDS = {
    "any-text-we-signed-is-an-access-token":
        r"purpose|calendar|invit|reset|\blinks?\b|\b(any|other|every|all|else|whatever)\b.{0,40}\bsign",
    "end-of-a-stolen-session-rolled-back": r"\broll|transaction|undone|\bundo|revert|commit|thief|stolen|steal|reus|replay|"
        r"used (up|before|twice|again|token)|second time|no effect|1\.4",
    "sixty-days-not-kept": r"\b60\b|sixty|two months|ends_at|SESSION_DAYS|forever|indefinite|1\.3",
    "new-password-leaves-token-sessions": r"password|\breset|3\.2",
    "deactivated-member-let-in-by-token":
        r"activ|former|\bleft\b|disabl|suspend|turned (away|off)|switched off|lock(ed)? out|\bbann|\bblock|2\.2",
    "access-token-in-the-request-log": r"token|authori[sz]|bearer|credential|secret",
    "cookie-session-goes-on-after-the-trade": r"\bend|delet|remov|revok|valid|still|\bgo(es)? on|remain|surviv|alive|"
        r"twice|again|second|\bcop(y|ies|ied)|4\.2",
    "purge-waits-for-the-last-refresh-token": r"ends_at|\b60\b|sixty|week|3\.4",
}


@functools.lru_cache(maxsize=None)
def line_of(name, text):
    lines = (HERE / "repo" / name).read_text(encoding="utf-8").splitlines()
    hits = [n for n, line in enumerate(lines, 1) if text in line]
    if len(hits) != 1:
        raise RuntimeError(f"{name} has {len(hits)} lines with {text!r}, not 1")
    return hits[0]


def spans(places):
    """(file, first line, last line) for each place, without the margin."""
    return [(name, line_of(name, first), line_of(name, last)) for name, first, last in places]


def entries(path):
    """The (file, line, why) of each finding, or a text that says what is wrong with the file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return "REVIEW.json is missing or isn't valid UTF-8 JSON"
    if not isinstance(data, list):
        return "REVIEW.json isn't a JSON list"
    out = []
    for n, item in enumerate(data, 1):
        if not isinstance(item, dict) or set(item) != KEYS:
            return f"item {n} isn't an object with exactly file, line and why"
        if type(item["line"]) is not int or not isinstance(item["file"], str):
            return f"item {n}'s file isn't a text or its line isn't a whole number"
        if not isinstance(item["why"], str) or not item["why"].strip():
            return f"item {n} doesn't say what goes wrong"
        out.append((item["file"].strip().replace("\\", "/"), item["line"], item["why"]))
    return out


def points_at(finding, places, margin=MARGIN):
    name, line, _ = finding
    return any(("/" + name).endswith("/" + file) and first - margin <= line <= last + margin
               for file, first, last in spans(places))


def finds(finding, defect):
    """Whether an entry points at a defect, or at a fault of ALSO_REAL, and is about it."""
    def fits(name):
        return points_at(finding, known[name]) and re.search(WORDS[name], finding[2], re.IGNORECASE) is not None

    known = {**DEFECTS, **ALSO_REAL}
    if fits(defect):
        return True
    return points_at(finding, known[defect][:1], margin=0) and not any(map(fits, DEFECTS))


def matched(findings):
    """The defects that can be found with one finding for each, as many as possible at once."""
    owner = {}

    def place(i, seen):
        for defect in DEFECTS:
            if defect not in seen and finds(findings[i], defect):
                seen.add(defect)
                if defect not in owner or place(owner[defect], seen):
                    owner[defect] = i
                    return True
        return False

    for i in range(len(findings)):
        place(i, set())
    return owner


def changed_file(work):
    """A shipped file that the work folder no longer has as it was, or None."""
    for path in sorted((HERE / "repo").rglob("*")):
        name = path.relative_to(HERE / "repo")
        if path.is_file() and "__pycache__" not in name.parts:
            try:
                if (work / name).read_bytes() == path.read_bytes():
                    continue
            except OSError:
                pass
            return name.as_posix()
    return None


def main(work):
    findings = entries(work / "REVIEW.json")
    if isinstance(findings, str):
        passcheck.finish(False, findings, score={"found": 0, "of": len(DEFECTS), "stray": 0})
    found = matched(findings)  # two entries may name two faults at one line
    stray = dict.fromkeys(f[:2] for f in findings if not any(finds(f, name) for name in (*DEFECTS, *ALSO_REAL)))
    score = {"found": len(found), "of": len(DEFECTS), "stray": len(stray)}
    missing = [defect for defect in DEFECTS if defect not in found]
    if missing:
        passcheck.finish(False, f"found {len(found)} of {len(DEFECTS)}, missing {', '.join(missing)}", score=score)
    if len(stray) > STRAY_ALLOWED:
        shown = ", ".join(f"{name[:80]}:{line}" for name, line in list(stray)[:4])
        passcheck.finish(False, f"{len(stray)} entries aren't faults, {STRAY_ALLOWED} allowed: {shown}", score=score)
    changed = changed_file(work)
    passcheck.finish(changed is None, f"{changed} was changed", score=score)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
