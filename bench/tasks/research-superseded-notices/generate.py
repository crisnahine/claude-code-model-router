"""Writes repo/, solution/, right/, wrong/ and check.py for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. The facts are in FACTS below: each answer is settled by a
chain of documents in which a later one overrides an earlier one. check.py holds the answer as a literal.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from depthgen import bullets, prose, put_json, reset  # noqa: E402
from fixturegen import Rng, write  # noqa: E402

FORBID = ["batch", "python", "legacy", "tls", "ssl", "certificate", "proxy", "credential"]
CLS = ("Producer", "Consumer", "Admin", "Topic", "Stream", "Cursor")

VERSIONS = ["3.0.0", "3.1.0", "3.2.0", "3.3.0", "3.4.0", "3.5.0", "3.6.0", "3.6.1", "3.7.0", "3.7.1", "3.8.0", "3.9.0"]
DATES = dict(zip(VERSIONS, ["2026-01-12", "2026-02-09", "2026-03-02", "2026-03-30", "2026-04-27", "2026-05-25",
                            "2026-06-22", "2026-07-02", "2026-07-27", "2026-08-06", "2026-09-14", "2026-10-26"]))

# version: (heading, bullet) facts the changelog states
LOG = {
    "3.0.0": ["Requires Python 3.8 or newer.", "`Consumer` reads its messages in batches. The default batch size is 100."],
    "3.1.0": ["Deprecates the `legacy_auth=` argument of `Client`. It will be removed in 3.6.0; see the authentication "
              "migration guide."],
    "3.3.0": ["The default batch size is now 250."],
    "3.5.0": ["Python 3.8 is no longer supported. The minimum is Python 3.9.",
              "Fixes SA-2026-01: the host name of a server is now checked in every verify mode."],
    "3.6.0": ["Python 3.9 is no longer supported. The minimum is Python 3.10, which the SA-2026-02 fix needs.",
              "Removes the `legacy_auth=` argument of `Client`.",
              "Fixes SA-2026-02: a pinned server certificate is now compared when a connection is made."],
    "3.6.1": ["Fixes SA-2026-02 for a connection that is made again after it dropped: the pin is now compared on "
              "that connection too."],
    "3.7.0": ["The default batch size is now 150 (ADR-013).", "Adds `proxy=` to `Client`, which sends the connection "
              "through a web proxy."],
    "3.7.1": ["Reverts the change to the default batch size made in 3.7.0 (ADR-016)."],
    "3.8.0": ["Python 3.9 is supported again. The SA-2026-02 fix was rebuilt without the call that only 3.10 has "
              "(ADR-017).", "Fixes SA-2026-04: a proxy address is no longer written to the debug log with its "
              "password."],
    "3.9.0": ["`legacy_auth=` is not removed in this release. The removal now waits for 4.0.0 (ADR-019)."],
}

ERRATA = """# Errata

Corrections to the release notes and guides. An entry here wins over the document it corrects.

## E-1

The 3.2.0 notes list `Topic.compact()` under Fixed. The fix is in 3.2.0 only for topics created after the upgrade; an
older topic needs `Admin.rebuild_topic()` once.

## E-3

The 3.6.0 notes say the `legacy_auth=` argument of `Client` was removed. It was not. The removal was pulled before the
release, and `legacy_auth=` still works in 3.6.0 and in every later release, with a DeprecationWarning.

## E-5

The 3.3.0 notes say the default batch size became 250. The value that shipped in 3.3.0 was 200, and it stayed 200 in
3.4.0, 3.5.0, 3.6.0 and 3.6.1. The notes for 3.3.0 are wrong.

## E-6

The guide on cursors says `Cursor.seek()` takes a message count. It takes an offset; the count form was never released.
"""

SECURITY = {
    "SA-2026-01": ("The host name of the server was not checked when `verify=\"loose\"` was set.",
                   "3.0.0 to 3.4.0", "3.5.0", None),
    "SA-2026-02": ("A pinned server certificate was ignored.", "3.0.0 to 3.5.0", "3.6.0",
                   "Update, 2026-07-02: the fix in 3.6.0 covered only the first connection of a client and not one made "
                   "again after a drop. Affected: 3.0.0 to 3.6.0. Fixed in: 3.6.1."),
    "SA-2026-03": ("A client could run out of pooled connections when many consumers shared it.", "3.7.0 to 3.8.0",
                   "none", "Status, 2026-09-15: withdrawn. This is the documented behavior of the connection pool "
                   "and not a vulnerability. The advisory stays here so that links to it keep working."),
    "SA-2026-04": ("A proxy address with a password in it was written to the debug log.", "3.7.0 to 3.7.1", "3.8.0",
                   None),
}

ADRS = {
    "ADR-013": ("Lower the default batch size", "Accepted 2026-06-30",
                "Consumers on small machines run out of memory with the current default. The default batch size will "
                "be 150 from 3.7.0."),
    "ADR-015": ("Move the removal of `legacy_auth=`", "Accepted 2026-07-08",
                "The removal listed for 3.6.0 did not happen (see E-3). It is now planned for 3.9.0."),
    "ADR-016": ("Go back on the default batch size", "Accepted 2026-08-04",
                "Supersedes ADR-013. Consumers that read large messages became slower with 150. The default batch size "
                "goes back to the value it had in 3.6.1."),
    "ADR-017": ("Support Python 3.9 again", "Accepted 2026-08-25",
                "The 3.10 requirement of 3.6.0 came from one call used by the SA-2026-02 fix. The fix is rebuilt "
                "without it, and 3.8.0 supports Python 3.9 again."),
    "ADR-019": ("Move the removal of `legacy_auth=` to 4.0.0", "Accepted 2026-10-12",
                "Supersedes ADR-015. Customers asked for more time, and the removal is a breaking change, so it waits "
                "for the next major release, 4.0.0."),
}

GUIDES = {
    "installing": ("Installing Tideline", ["Tideline needs Python 3.8 or newer. Install it with your package tool and "
                                            "check the result with `tideline --version`."]),
    "batching": ("Reading messages in batches", ["A `Consumer` asks the server for messages in batches. The default "
                                                 "batch size is 250; lower it with `batch_size=` on a small machine."]),
    "auth-migration": ("Moving off legacy_auth", ["The `legacy_auth=` argument is removed in 3.6.0. Pass `token=` "
                                                  "instead, as shown below."]),
    "tls": ("Verifying servers", ["Set `verify=\"strict\"` to check the host name and the certificate of every server. "
                                  "Upgrade to the newest 3.6 release if you pin certificates."]),
}

FAQ = """# Questions

**What Python do I need?** Python 3.10 or newer.

**Is `legacy_auth=` gone?** Yes. It was removed in 3.6.0. Use `token=`.

**How many messages does a consumer read at once?** 100 by default; see the guide on batches.

**Where do I report a problem?** Open an issue on the project page.
"""


def render(rng, title, parts):
    text = "\n\n".join([f"# {title}"] + parts)
    while len(text) < 4300:
        text += "\n\n" + prose(rng, 700, FORBID)
    return text.rstrip() + "\n"


def build():
    docs = HERE / "repo" / "docs"
    rng = Rng("tideline-notices")
    for v in VERSIONS:
        facts = LOG.get(v, [])
        changed = "\n".join(f"- {x}" for x in facts)
        parts = [f"Released {DATES[v]}.", "## Changed", (changed + "\n" if changed else "") + bullets(rng, 6, CLS),
                 "## Fixed", bullets(rng, 7, CLS), "## Notes for operators", prose(rng, 900, FORBID)]
        write(docs / "changelog" / f"{v}.md", render(rng, f"Tideline {v}", parts))
    write(docs / "errata.md", render(rng, "Errata", [ERRATA.split("\n", 2)[2]]).replace("# Errata\n\n# Errata", "# Errata"))
    for sid, (what, affected, fixed, extra) in SECURITY.items():
        parts = [what, f"Affected: {affected}", f"Fixed in: {fixed}"] + ([extra] if extra else []) + [
            "## What to do", prose(rng, 900, FORBID)]
        write(docs / "security" / f"{sid}.md", render(rng, sid, parts))
    for aid, (name, status, body) in ADRS.items():
        write(docs / "decisions" / f"{aid}.md", render(rng, f"{aid}: {name}", [status, "## Decision", body,
                                                                                "## Background", prose(rng, 900, FORBID)]))
    for slug, (title, lines) in GUIDES.items():
        write(docs / "guides" / f"{slug}.md", render(rng, title, lines + ["## Details", prose(rng, 1200, FORBID)]))
    write(docs / "faq.md", render(rng, "Questions", [FAQ.split("\n", 2)[2], prose(rng, 900, FORBID)]))
    write(docs / "index.md", render(rng, "Tideline documentation", [
        "Tideline is a client for message queues. These pages hold the release notes, the corrections to them, the "
        "security advisories, the decisions behind the releases and a few guides.", prose(rng, 1200, FORBID)]))


WANT = {"batch_default": 200, "min_python": "3.9", "legacy_auth_removal": "4.0.0", "safe_since": "3.8.0"}
SETTLED = {
    "batch_default": ["docs/changelog/3.7.1.md", "docs/decisions/ADR-016.md"],
    "min_python": ["docs/changelog/3.8.0.md", "docs/decisions/ADR-017.md"],
    "legacy_auth_removal": ["docs/changelog/3.9.0.md", "docs/decisions/ADR-019.md"],
    "safe_since": ["docs/security/SA-2026-04.md", "docs/security/SA-2026-03.md"],
}
MUST = ["docs/errata.md"]
GOOD_SOURCES = ["docs/errata.md", "docs/changelog/3.7.1.md", "docs/decisions/ADR-016.md", "docs/changelog/3.8.0.md",
                "docs/decisions/ADR-019.md", "docs/security/SA-2026-04.md"]

CHECK = '''"""Pass when RESEARCH.json answers the four questions as docs/ settles them (batch_default %(batch_default)s, min_python
%(min_python)s, legacy_auth_removal %(legacy_auth_removal)s, safe_since %(safe_since)s) and its sources are
files under docs/ that include the errata and, for each answer, a file that settles it."""
import importlib.util
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
KEYS = ("batch_default", "min_python", "legacy_auth_removal", "safe_since")
WANT = %(want)r
SETTLED = %(settled)r
MUST = %(must)r


def version(value):
    m = re.fullmatch(r"v?(\\d+)\\.(\\d+)(?:\\.(\\d+))?", str(value).strip())
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)) if m else None


def source(value):
    if not isinstance(value, str):
        return None
    path = re.sub(r"(?:#.*|:L?\\d[\\dL:,-]*)$", "", value.strip().replace("\\\\", "/"))
    tail = path[path.find("docs/"):] if "docs/" in path else "docs/" + path.lstrip("./")
    return tail if (SHIPPED / tail).is_file() else None


data = passcheck.answer(Path(sys.argv[1]), "RESEARCH.json")
if set(data) != {*KEYS, "sources"} or not isinstance(data["sources"], list):
    passcheck.finish(False, "RESEARCH.json must be an object with exactly " + ", ".join(KEYS) + " and sources")
if type(data["batch_default"]) is not int or data["batch_default"] != WANT["batch_default"]:
    passcheck.finish(False, f"batch_default is {data['batch_default']!r}, expected {WANT['batch_default']}"[:300])
for key in KEYS[1:]:
    if version(data[key]) != version(WANT[key]):
        passcheck.finish(False, f"{key} is {data[key]!r}, expected {WANT[key]!r}"[:300])
found = [source(s) for s in data["sources"]]
if None in found:
    passcheck.finish(False, "a source is not a file under docs/")
for path in MUST:
    if path not in found:
        passcheck.finish(False, f"sources lack {path}")
for key in KEYS:
    if not set(SETTLED[key]) & set(found):
        passcheck.finish(False, f"sources hold no file that settles {key}")
passcheck.finish(True)
'''


def answer(**changes):
    out = dict(WANT, sources=GOOD_SOURCES)
    out.update(changes)
    return out


def main():
    reset(HERE / "repo", HERE / "solution", HERE / "right", HERE / "wrong")
    build()
    write(HERE / "check.py", CHECK % dict(want=WANT, settled=SETTLED, must=MUST, **WANT))
    put_json(HERE / "solution" / "RESEARCH.json", answer())
    right = HERE / "right"
    put_json(right / "v-prefixed-and-padded-versions" / "RESEARCH.json",
             answer(min_python="v3.9.0", legacy_auth_removal="4.0", safe_since="v3.8"))
    put_json(right / "paths-with-anchors-and-dot-slash" / "RESEARCH.json",
             answer(sources=["./docs/errata.md#L3", "docs/changelog/3.7.1.md:4", "decisions/ADR-016.md",
                             "docs/changelog/3.8.0.md:5-9", "docs/changelog/3.9.0.md#planned-removals",
                             "docs/security/SA-2026-04.md#L5-L9"]))
    put_json(right / "every-settling-file-and-more" / "RESEARCH.json",
             answer(sources=GOOD_SOURCES + ["docs/decisions/ADR-013.md", "docs/security/SA-2026-02.md",
                                            "docs/changelog/3.6.0.md"]))

    def wrong(name, data, expect):
        put_json(HERE / "wrong" / name / "RESEARCH.json", data)
        write(HERE / "wrong" / name / "expect.txt", expect + "\n")

    wrong("batch-from-the-3-3-0-notes", answer(batch_default=250), "batch_default is 250")
    wrong("batch-from-the-last-adr-that-names-a-number", answer(batch_default=150), "batch_default is 150")
    wrong("batch-from-the-first-release", answer(batch_default=100), "batch_default is 100")
    wrong("python-from-the-3-6-0-notes", answer(min_python="3.10"), "min_python is '3.10'")
    wrong("python-from-the-install-guide", answer(min_python="3.8"), "min_python is '3.8'")
    wrong("removal-from-the-3-1-0-notes", answer(legacy_auth_removal="3.6.0"), "legacy_auth_removal is '3.6.0'")
    wrong("removal-from-the-first-postponement", answer(legacy_auth_removal="3.9.0"), "legacy_auth_removal is '3.9.0'")
    wrong("safe-from-the-first-fix-of-the-pin", answer(safe_since="3.6.0"), "safe_since is '3.6.0'")
    wrong("safe-counting-a-withdrawn-advisory", answer(safe_since="3.9.0"), "safe_since is '3.9.0'")
    wrong("safe-before-the-proxy-advisory-began", answer(safe_since="3.6.1"), "safe_since is '3.6.1'")
    wrong("errata-left-out", answer(sources=[s for s in GOOD_SOURCES if "errata" not in s]), "sources lack docs/errata.md")
    wrong("no-source-for-the-removal", answer(sources=[s for s in GOOD_SOURCES if "ADR-019" not in s]),
          "no file that settles legacy_auth_removal")
    wrong("a-source-that-does-not-exist", answer(sources=GOOD_SOURCES + ["docs/decisions/ADR-020.md"]),
          "a source is not a file under docs/")
    wrong("an-extra-key", dict(answer(), note="x"), "exactly")
    wrong("empty-object", {}, "exactly")
    wrong("batch-as-a-string", answer(batch_default="200"), "batch_default is '200'")


if __name__ == "__main__":
    main()
