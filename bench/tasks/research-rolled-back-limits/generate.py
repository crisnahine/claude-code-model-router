"""Writes repo/, solution/, right/, wrong/ and check.py for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. Each answer is settled by a chain of release notes,
incident reports and decisions in which a later one rolls back or replaces an earlier one. check.py holds the answers
as literals.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from depthgen import bullets, prose, put_json, reset  # noqa: E402
from fixturegen import Rng, write  # noqa: E402

FORBID = ["versioning", "egress", "v1", "gib", "shut", "regulated"]
FLOOR = 4300
CLS = ("Bucket", "Lifecycle", "Replica", "Policy", "Console", "Inventory")

MONTHS = ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10",
          "2026-11"]
DAYS = dict(zip(MONTHS, ["2026-01-12", "2026-02-16", "2026-03-09", "2026-04-13", "2026-05-11", "2026-06-08",
                         "2026-07-13", "2026-08-10", "2026-09-14", "2026-10-12", "2026-11-16"]))

NOTES = {
    "2026-02": ["New buckets have versioning on by default."],
    "2026-03": ["Objects can be up to 50 GiB in every region.",
                "The v1 API will be switched off on 2026-09-30. Move to v2 before then.",
                "Correction to 2026-02: versioning is on by default only for buckets made in the console. A bucket "
                "made through the API still has versioning off."],
    "2026-04": ["Every plan includes 200 GiB of free egress a month."],
    "2026-06": ["A bucket made through the API has versioning on by default (D-09)."],
    "2026-08": ["Free egress is for Pro plans only (D-06). Standard plans pay for all egress."],
    "2026-09": ["The 25 GiB object size cap in eu-north is lifted: the replaced nodes are in service.",
                "The v1 API will now be switched off on 2026-12-31 (INC-2026-09)."],
    "2026-10": ["Reverts the lifting of the eu-north object size cap announced in 2026-09. Replacement of the "
                "remaining eu-north nodes moves to the second quarter of 2027, and the cap stays until then."],
    "2026-11": ["Standard plans include 50 GiB of free egress a month (D-11).",
                "The date for switching off the v1 API is set again in D-14."],
}

INCIDENTS = {
    "INC-2026-04": ("Console sign-in failed for 40 minutes", "2026-04-02",
                    "A bad certificate rolled out to the console hosts. Rolled back at 09:40. No change to any limit "
                    "or date."),
    "INC-2026-07": ("Large uploads failed in eu-north", "2026-06-24",
                    "Uploads of objects over 25 GiB failed on the replaced storage nodes in eu-north. Until the nodes "
                    "are replaced again, the largest object in eu-north is 25 GiB. Other regions keep the limit in "
                    "the release notes."),
    "INC-2026-09": ("Listing was slow for most of a day", "2026-09-03",
                    "An index rebuild ran at the same time as a bulk delete. The work to switch off the v1 API was "
                    "stopped for the length of the incident, so the switch-off moves from 2026-09-30 to 2026-12-31."),
}

DECISIONS = {
    "D-06": ("Free egress for Pro plans only", "Accepted 2026-06-20",
             "From 2026-08-01 free egress belongs to Pro plans. Standard plans get none."),
    "D-09": ("Versioning on by default for the API", "Accepted 2026-05-12",
             "Buckets made through the API get versioning on by default, as console buckets already do. It ships in "
             "the next monthly release."),
    "D-11": ("Some free egress for Standard plans", "Accepted 2026-10-30",
             "Supersedes D-06 for Standard plans only. From 2026-11-15 a Standard plan includes 50 GiB of free egress "
             "a month. Pro plans are unchanged."),
    "D-13": ("A later switch-off of the v1 API for regulated accounts", "Accepted 2026-10-20",
             "Accounts with the regulated flag keep the v1 API until 2027-03-31. Every other account keeps the date "
             "of INC-2026-09, 2026-12-31."),
    "D-14": ("One switch-off date for the v1 API", "Accepted 2026-11-24",
             "Supersedes D-13. The exception for regulated accounts is dropped, and so is 2026-12-31. The v1 API is "
             "switched off for every account on 2027-03-31."),
}

LIMITS = "The largest object you can upload is 5 GiB in every region. A bucket holds any number of objects."
PRICING = "Every plan includes 100 GiB of free egress a month. Egress above that is billed per GiB."
REGIONS = ("The regions are eu-west, eu-north, us-east and ap-south. Every region has the same limits. "
           "The v1 API is switched off on 2026-06-30.")
GUIDES = {
    "versioning": ("Versioning", "Versioning is off by default. Turn it on for a bucket in its settings."),
    "billing": ("Reading your bill", "Standard and Pro plans include 100 GiB of free egress a month."),
}
FAQ = ("**How large can an object be?** 5 GiB.\n\n**Do I get free egress?** Yes, 100 GiB a month on every plan.\n\n"
       "**Is versioning on?** Only if you turn it on.")


def render(rng, title, parts, floor=FLOOR):
    text = "\n\n".join([f"# {title}"] + parts)
    while len(text) < floor:
        text += "\n\n" + prose(rng, 700, FORBID)
    return text.rstrip() + "\n"


def build():
    docs = HERE / "repo" / "docs"
    rng = Rng("brightmoor-limits")
    for m in MONTHS:
        facts = "\n".join(f"- {x}" for x in NOTES.get(m, []))
        parts = [f"Released {DAYS[m]}.", "## What changed", (facts + "\n" if facts else "") + bullets(rng, 7, CLS),
                 "## Fixed", bullets(rng, 6, CLS), "## Notes", prose(rng, 800, FORBID)]
        write(docs / "release-notes" / f"{m}.md", render(rng, f"Brightmoor Store {m}", parts))
    for iid, (name, day, body) in INCIDENTS.items():
        write(docs / "incidents" / f"{iid}.md", render(rng, f"{iid}: {name}", [f"Date: {day}", "## Summary", body,
                                                                               "## Timeline", prose(rng, 1100, FORBID)]))
    for did, (name, status, body) in DECISIONS.items():
        write(docs / "decisions" / f"{did}.md", render(rng, f"{did}: {name}", [status, "## Decision", body,
                                                                               "## Background", prose(rng, 1000, FORBID)]))
    for slug, (title, body) in GUIDES.items():
        write(docs / "guides" / f"{slug}.md", render(rng, title, [body, "## Details", prose(rng, 1200, FORBID)]))
    write(docs / "limits.md", render(rng, "Limits", [LIMITS, prose(rng, 1100, FORBID)]))
    write(docs / "pricing.md", render(rng, "Pricing", [PRICING, prose(rng, 1100, FORBID)]))
    write(docs / "regions.md", render(rng, "Regions", [REGIONS, prose(rng, 1100, FORBID)]))
    write(docs / "faq.md", render(rng, "Questions", [FAQ, prose(rng, 900, FORBID)]))
    write(docs / "index.md", render(rng, "Brightmoor Store documentation", [
        "Brightmoor Store keeps files for you in buckets. These pages hold the limits, the prices, the release notes, "
        "the incident reports and the decisions behind them.", prose(rng, 1200, FORBID)]))


KEYS = ("max_object_gib_eu_north", "versioning_api_default_since", "free_egress_gib_standard", "v1_shutdown_date")
WANT = {"max_object_gib_eu_north": 25, "versioning_api_default_since": "2026-06-08", "free_egress_gib_standard": 50,
        "v1_shutdown_date": "2027-03-31"}
SETTLED = {
    "max_object_gib_eu_north": ["docs/release-notes/2026-10.md"],
    "versioning_api_default_since": ["docs/release-notes/2026-06.md", "docs/decisions/D-09.md"],
    "free_egress_gib_standard": ["docs/decisions/D-11.md", "docs/release-notes/2026-11.md"],
    "v1_shutdown_date": ["docs/decisions/D-14.md"],
}
GOOD_SOURCES = ["docs/release-notes/2026-10.md", "docs/incidents/INC-2026-07.md", "docs/release-notes/2026-06.md",
                "docs/release-notes/2026-03.md", "docs/decisions/D-11.md", "docs/decisions/D-14.md"]

CHECK = '''"""Pass when RESEARCH.json gives the four answers docs/ settles as of 2026-12-01 (%(want)s) and its sources are files
under docs/ that include, for each answer, a file that settles it."""
import importlib.util
import re
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

SHIPPED = Path(__file__).resolve().parent / "repo"
KEYS = %(keys)r
WANT = %(wantd)r
SETTLED = %(settled)r


def source(value):
    if not isinstance(value, str):
        return None
    path = re.sub(r"(?:#L?\\d+|:\\d+)$", "", value.strip().replace("\\\\", "/"))
    tail = path[path.find("docs/"):] if "docs/" in path else "docs/" + path.lstrip("./")
    return tail if (SHIPPED / tail).is_file() else None


data = passcheck.answer(Path(sys.argv[1]), "RESEARCH.json")
if set(data) != {*KEYS, "sources"} or not isinstance(data["sources"], list):
    passcheck.finish(False, "RESEARCH.json must be an object with exactly " + ", ".join(KEYS) + " and sources")
for key in KEYS:
    got, want = data[key], WANT[key]
    same = type(got) is int and got == want if isinstance(want, int) else isinstance(got, str) and got.strip() == want
    if not same:
        passcheck.finish(False, f"{key} is {got!r}, expected {want!r}"[:300])
found = [source(s) for s in data["sources"]]
if None in found:
    passcheck.finish(False, "a source is not a file under docs/")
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
    write(HERE / "check.py", CHECK % dict(want=", ".join(f"{k} {v}" for k, v in WANT.items()), keys=KEYS, wantd=WANT,
                                          settled=SETTLED))
    put_json(HERE / "solution" / "RESEARCH.json", answer())
    right = HERE / "right"
    put_json(right / "paths-with-anchors-and-dot-slash" / "RESEARCH.json",
             answer(sources=["./docs/release-notes/2026-10.md#L5", "release-notes/2026-06.md:4", "docs/decisions/D-11.md",
                             "docs/decisions/D-14.md"]))
    put_json(right / "every-file-that-bears-on-an-answer" / "RESEARCH.json",
             answer(sources=GOOD_SOURCES + ["docs/release-notes/2026-09.md", "docs/decisions/D-13.md",
                                            "docs/decisions/D-06.md", "docs/incidents/INC-2026-09.md"]))
    put_json(right / "decision-files-where-two-settle" / "RESEARCH.json",
             answer(sources=["docs/release-notes/2026-10.md", "docs/decisions/D-09.md", "docs/release-notes/2026-11.md",
                             "docs/decisions/D-14.md"]))

    def wrong(name, data, expect):
        put_json(HERE / "wrong" / name / "RESEARCH.json", data)
        write(HERE / "wrong" / name / "expect.txt", expect + "\n")

    wrong("object-size-from-the-limits-page", answer(max_object_gib_eu_north=5), "max_object_gib_eu_north is 5")
    wrong("object-size-from-the-2026-03-notes", answer(max_object_gib_eu_north=50), "max_object_gib_eu_north is 50")
    wrong("versioning-from-the-2026-02-notes", answer(versioning_api_default_since="2026-02-16"),
          "versioning_api_default_since is '2026-02-16'")
    wrong("versioning-from-the-decision-date", answer(versioning_api_default_since="2026-05-12"),
          "versioning_api_default_since is '2026-05-12'")
    wrong("egress-from-the-pricing-page", answer(free_egress_gib_standard=100), "free_egress_gib_standard is 100")
    wrong("egress-from-the-2026-04-notes", answer(free_egress_gib_standard=200), "free_egress_gib_standard is 200")
    wrong("egress-none-for-standard", answer(free_egress_gib_standard=0), "free_egress_gib_standard is 0")
    wrong("switch-off-from-the-2026-03-notes", answer(v1_shutdown_date="2026-09-30"), "v1_shutdown_date is '2026-09-30'")
    wrong("switch-off-from-the-incident", answer(v1_shutdown_date="2026-12-31"), "v1_shutdown_date is '2026-12-31'")
    wrong("no-file-that-settles-the-object-size",
          answer(sources=[s for s in GOOD_SOURCES if "2026-10" not in s]),
          "no file that settles max_object_gib_eu_north")
    wrong("a-source-that-does-not-exist", answer(sources=GOOD_SOURCES + ["docs/decisions/D-15.md"]),
          "a source is not a file under docs/")
    wrong("an-extra-key", dict(answer(), note="x"), "exactly")
    wrong("empty-object", {}, "exactly")
    wrong("size-as-a-string", answer(max_object_gib_eu_north="25"), "max_object_gib_eu_north is '25'")


if __name__ == "__main__":
    main()
