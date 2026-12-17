"""Shared pieces for the generate.py of the depth tasks: filler prose that never touches a task's facts, the answer
folders (solution/, right/, wrong/) and the unified diff of a change. Run by a generator only, never by a check."""
import difflib
import json
import shutil
from pathlib import Path

from fixturegen import Rng, write

THINGS = """cursor mirror quota ticket lease shard probe digest cohort ledger window anchor bucket beacon channel
cluster journal marker ingest outbox relay sentinel stencil tracker vault worker handle registry archive
gateway fabric ribbon socket spool tally upload voucher widget zone lattice plateau signal summary
index label lookup mapper parser planner packer sorter filter buffer hopper loader merger metric""".split()
VERBS = """collects trims rotates indexes validates folds renames pins flushes samples merges expires stages
scans mirrors tags routes tracks counts pairs sorts signs unpacks reorders schedules rebuilds compacts replays""".split()
ADJ = """quiet narrow steady plain coarse tidy shared local remote cold warm short long stable fixed loose strict
sparse dense linked nested parallel serial private public""".split()

PARAS = [
    "The {a} {t} is created when the first {u} reaches it and is kept until nothing has used it for {n} {unit}. "
    "While it is kept, every {u} that arrives is added to it in the order received, and a {u} that is already in it "
    "is left where it is. Operators who want the {t} to be dropped sooner can set the `{k}` option, which takes a "
    "whole number of {unit} and refuses anything below {m}.",
    "To inspect a {t}, run `{tool} show {t}` and read the lines it prints. The first line names the {t}, the second "
    "gives the number of {u} waiting, and the rest list the {u} in the order they will be handled. A {u} marked with "
    "an asterisk has been seen before and will be skipped. The listing stops after {n} lines unless `--all` is given.",
    "The `{k}` option sets how long the {t} {v} its {u} before it gives up on them. It accepts a number followed by "
    "`s`, `m` or `h`, and a bare number counts as {unit}. A value of 0 turns the wait off. The option is read once "
    "when the {t} starts, so a change needs a restart of the {t} to take effect.",
    "Each {t} writes a short line to its log when it starts and when it stops, and one line for every {n} {u} it "
    "handles in between. The lines are in plain text, one per line, with the time first. Nothing in the log is "
    "needed for the {t} to work, and it can be moved or removed while the {t} runs.",
    "When two {t} objects share a {u}, the one that was created first keeps it. The other reports the clash in its "
    "log and carries on with its remaining {u}. This is the same on every platform and does not depend on the order "
    "in which the {t} objects were listed in the file.",
    "The {a} form of the `{tool}` command prints the {u} of a {t} as a table with {n} columns. The widths of the "
    "columns follow the longest value in each, up to {m} characters, and anything longer is cut with three dots. Use "
    "`--json` to get the full values in a form that other programs can read.",
    "A {t} can be paused with `{tool} pause {t}` and started again with `{tool} resume {t}`. While it is paused it "
    "keeps the {u} it already has and refuses new ones with a message that names the {t}. A pause lasts until the "
    "next resume, even if the process that asked for it has gone away.",
    "The example below shows a {a} setup with one {t} and {n} {u}. Copy it to a new file, change the name of the {t}, "
    "and run `{tool} check` on the file before you use it. The check reads the file and prints one line for each "
    "problem it finds, or nothing when the file is fine.",
    "Sizes are given in bytes unless a unit follows the number. The units are `KB`, `MB` and `GB`, each a power of "
    "1024 of the one before. A size of 0 means no limit for the `{k}` option and is an error for every other one. "
    "Spaces between the number and the unit are ignored.",
    "If a {u} cannot be read, the {t} writes the reason to its log, sets the {u} aside and goes on. A {u} that was "
    "set aside is kept for {n} {unit} and can be fetched with `{tool} fetch {t}`. After that it is removed without "
    "further notice, so check the log if you expect one to be missing.",
]
UNITS = ["seconds", "minutes", "hours", "days", "milliseconds"]
TOOLS = ["plan", "spool", "hub", "ctl", "relayctl", "stagectl"]
OPTION_WORDS = ["quiet", "linger", "grace", "settle", "spread", "window", "drain", "spacing", "backlog", "reserve"]


def prose(rng, floor, forbid=()):
    """Paragraphs of neutral reference text, at least `floor` characters, none naming a word of `forbid`."""
    out, size = [], 0
    while size < floor:
        text = PARAS[rng.below(len(PARAS))].format(
            a=rng.pick(ADJ), t=rng.pick(THINGS), u=rng.pick(THINGS), v=rng.pick(VERBS), n=rng.between(3, 90),
            m=rng.between(1, 9), unit=rng.pick(UNITS), tool=rng.pick(TOOLS),
            k=rng.pick(OPTION_WORDS) + "_" + rng.pick(["after", "limit", "ms", "count", "mode"]))
        out.append(text)
        size += len(text) + 2
    body = "\n\n".join(out)
    low = body.lower()
    for word in forbid:
        assert word.lower() not in low, f"filler holds {word!r}"
    return body


def bullets(rng, count, classes=("Producer", "Consumer", "Admin", "Topic", "Stream", "Cursor")):
    """Change-log bullets about made-up calls that touch no task fact."""
    lines = []
    for _ in range(count):
        cls, thing, verb = rng.pick(classes), rng.pick(THINGS), rng.pick(VERBS)
        form = rng.below(5)
        if form == 0:
            lines.append(f"- `{cls}.{thing}()` now {verb[:-1] if verb.endswith('s') else verb}s its own {rng.pick(THINGS)} first.")
        elif form == 1:
            lines.append(f"- Fixed `{cls}.{thing}()` returning an empty {rng.pick(THINGS)} after the {rng.pick(THINGS)} was {rng.pick(['closed', 'paused', 'renamed'])}.")
        elif form == 2:
            lines.append(f"- Added the `{rng.pick(OPTION_WORDS)}_{rng.pick(['ms', 'count', 'mode'])}` option to `{cls}.{thing}()`; it takes a whole number and defaults to {rng.between(1, 60)}.")
        elif form == 3:
            lines.append(f"- The `{thing}` message of `{cls}` now names the {rng.pick(THINGS)} it refers to.")
        else:
            lines.append(f"- `{cls}.{thing}()` no longer logs a line for every {rng.pick(THINGS)} it skips.")
    return "\n".join(lines)


def put_json(path, data, **kw):
    write(Path(path), json.dumps(data, indent=kw.pop("indent", 2), **kw) + "\n")


def reset(*folders):
    for folder in folders:
        shutil.rmtree(folder, ignore_errors=True)


def unified(name, before, after):
    """A git-style unified diff of one file."""
    lines = difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True),
                                 f"a/{name}", f"b/{name}", n=3)
    text = "".join(lines)
    return f"diff --git a/{name} b/{name}\n" + text if text else ""


NEUTRAL = [
    "These pages are kept by the team that owns the process they describe. If a page here and what a person told you "
    "differ, the page wins, and the person should be asked to fix the page.",
    "A change to a page is reviewed by one other person before it is merged. The reviewer reads the change and does not "
    "have to check the rest of the page.",
    "Pages are written in plain text with a little Markdown. A page that does not render in the viewer should be "
    "reported to the team, with the name of the page.",
    "Questions about a page go to the team's queue and not to the person who last edited it. The queue is read every "
    "working day by whoever is on duty.",
    "Each page has a title on its first line and no other title. Sections start with a heading, and a heading is not "
    "changed once other pages link to it.",
    "When a page is replaced, the old version moves to the archive folder and says on its first line that it is "
    "replaced. Nothing in the archive decides anything.",
    "The files in this repository are copies. The place where the data first enters the process is the system of "
    "record, and a mistake found in a copy is fixed there first.",
    "Numbers in these pages are written with digits and no thousands separator. A date is written year, month, day, "
    "with two digits for the month and the day.",
    "If a rule on a page seems to give an odd result, the page is probably missing a case. Tell the team, and keep "
    "applying the rule as it is written until the page changes.",
    "Examples on a page show one way to apply a rule and are not a complete list of the cases the rule covers. Where an "
    "example and its rule differ, the rule wins.",
    "A page is read from the top. A rule that comes later in the page may narrow an earlier one, and the page says so "
    "when it does.",
    "The team keeps a short list of questions that came up more than once. The list is at the end of the folder and "
    "is cleared out every quarter.",
    "Every name used on a page is a name that exists in the files next to it. A name that does not exist is a mistake in "
    "the page and should be reported.",
    "Work through the cases one at a time and write each result down before going on to the next. A result that is "
    "worked out in your head is the likeliest to be wrong.",
    "Where a page says that something is counted, it is counted once. Two entries for the same thing are one thing "
    "unless the page says otherwise.",
    "A file that is empty, or that holds only a name, is kept on purpose. It marks a case that exists and has nothing "
    "to add to the defaults.",
    "The people who use these pages are not always the people who wrote them. A page should make sense to someone who "
    "has not seen the earlier ones, and short pages are better than clever ones.",
    "The files are checked into version control. The history of a file shows who changed it and when, and a change "
    "that has to be undone is undone by a new change and not by editing the history.",
    "Spelling follows the team's usual style. Where a word has two spellings, either is accepted by the tools that "
    "read these files, and the tools do not care about case in names of files.",
    "Large lists on a page are kept in the order a person would look for an item. Where there is no such order they are "
    "kept in the order the items were added.",
    "If you find two pages that disagree and neither says it replaces the other, treat the one with the later "
    "date at its top as the newer, and report the clash.",
    "This folder is read by people and by programs. A program reads only the files it was told to read, and a person "
    "may read more. The result a person works out should match what a program would give.",
    "A table on a page is part of its rule, and a note under a table is part of the table. Read the note before "
    "applying the table to a case.",
    "Be careful with edge values. A rule that says up to a number includes the number, and a rule that says below a "
    "number does not.",
    "The team reviews the pages once a year. A page that nobody has needed in the year is read again and, if it still "
    "holds, is kept with a new review date.",
    "New people on the team read the folder from the top, one page at a time, before they handle a case alone. The first "
    "few cases they handle are looked at by a second person.",
    "A mistake in a page that has already been used to decide cases is reported to the team lead. The cases are not "
    "reopened unless the lead says so, and the page is fixed for the cases that come next.",
    "The tools that read these files are small and strict. They stop on a file they cannot read and name the file, so a "
    "stray character in a file is found the day it is added.",
    "Where a page lists several steps, the steps are numbered so that a case file or a message can refer to a step by "
    "its number. The numbers are not reused after a step is removed.",
    "A number in a table is exact. When a rule needs a rounded number, the page says which way to round and when to "
    "round, and the rounding is done once, at the point the page names.",
    "If two rules on a page could both apply to a case, the page says which one comes first. When it does not say, the "
    "rule that is more specific to the case is applied before the more general one.",
    "The team keeps no private copies of these pages. A page that somebody has saved elsewhere is out of date as soon "
    "as the page here changes, and the saved copy should be thrown away.",
    "Pages use the names of things as they appear in the files, in the same case. A name written in a different case in "
    "a page is a typing mistake, and the name in the files is the right one.",
    "Time is kept in one clock for each file, and a file says which. Where a file does not say, it is the local clock "
    "of the place the file is about.",
    "A checklist at the foot of a page lists what to look at before closing a case. It is there to help and is not a "
    "second set of rules.",
    "Do not guess what a missing value should be. A value that is not in the files is not part of the rules, and a "
    "case that needs one is set aside and reported to the team.",
    "The pages do not change during a review of cases. When a page has to change in the middle of a review, the "
    "review is finished on the old page and the new page is used for the next one.",
    "Short sentences are used so the rules can be quoted. A long sentence on a page is a sign that it should be split "
    "in two, and the team splits it when it finds one.",
    "Tables are kept narrow, so that they can be read on a small screen. A wide table is split by its first column and "
    "the parts are given one after the other.",
    "Contact details of the team are on the front page of the whole folder. They are not repeated here, so that they "
    "need changing in one place only.",
    "Every case has one result. A case that seems to have two results is read again from the start, because one of the "
    "two comes from a rule that does not apply to it.",
]


def fill(rng, text, floor=4300):
    """`text` with neutral paragraphs added, each at most once, until it is `floor` characters long."""
    pool = rng.shuffled(NEUTRAL)
    while len(text) < floor:
        text += "\n\n" + pool.pop()
    return text.rstrip() + "\n"
