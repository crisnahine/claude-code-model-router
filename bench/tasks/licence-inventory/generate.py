"""Writes repo/, solution/, right/, wrong/, task.json and facts.py for this task from one table of packages, the same
bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. Each package's version and licence are chosen here, written
into its files, and held in facts.py, which check.py loads, so a grade never runs this file.
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fixturegen import Rng, write  # noqa: E402

COUNT = 50
SEED = 60313

MIT = """MIT License

Copyright (c) {year} {holder}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
BSD3 = """BSD 3-Clause License

Copyright (c) {year}, {holder}
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its
   contributors may be used to endorse or promote products derived from
   this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
"""
ISC = """ISC License

Copyright (c) {year}, {holder}

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND
FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS
OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER
TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF
THIS SOFTWARE.
"""
APACHE = """                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

Copyright {year} {holder}

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""
GPL = """{name} - {summary}
Copyright (C) {year} {holder}

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""
MPL = """{name} - {summary}
Copyright {year} {holder}

This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at http://mozilla.org/MPL/2.0/.
"""
TEXTS = {"MIT": ("LICENSE", MIT), "BSD-3-Clause": ("LICENSE", BSD3), "ISC": ("LICENSE", ISC),
         "Apache-2.0": ("LICENSE", APACHE), "GPL-3.0-or-later": ("COPYING", GPL), "MPL-2.0": ("LICENSE.txt", MPL)}
DUAL_FILE = {"MIT": "LICENSE-MIT", "Apache-2.0": "LICENSE-APACHE", "GPL-3.0-or-later": "LICENSE-GPL", "MPL-2.0": "LICENSE-MPL"}
ALLOWED = {"MIT", "BSD-3-Clause", "ISC", "Apache-2.0"}

SINGLE = ["MIT"] * 15 + ["BSD-3-Clause"] * 8 + ["ISC"] * 6 + ["Apache-2.0"] * 8 + ["GPL-3.0-or-later"] * 4 + ["MPL-2.0"] * 4
DUAL = [("Apache-2.0", "MIT")] * 3 + [("GPL-3.0-or-later", "MIT"), ("GPL-3.0-or-later", "MPL-2.0")]

PRE = "quill node brisk tern flint cedar plume slate onyx rill sable thistle wren yarrow zephyr amber birch cobalt dune ember".split()
SUF = "bar mark kit pipe gate wire loom stack grid forge cache lens relay parse drift scan weave patch".split()
HOLDERS = ["the quillbar authors", "Northgate Open Tools", "A. Lindqvist and contributors", "Redmere Software Collective",
           "the Ostrava developers", "Marlow Labs", "J. Okafor", "the Penwick project", "Saltmarsh Contributors"]
BLURBS = ["Reads and checks a stream of records and reports the ones that do not fit the schema.",
          "Small helpers for retrying work with a delay that grows after each failure.",
          "Turns a folder of templates into files, with a cache so a rebuild only redoes what changed.",
          "Parses dates written in the many ways people type them and returns one clean form.",
          "A thin layer over the platform's file watcher that hides its differences between systems.",
          "Builds and signs a short-lived token from a set of claims and checks it on the way back.",
          "Splits long text into pieces that respect sentence and paragraph breaks.",
          "Keeps a bounded queue of jobs in memory and hands them to workers in order."]
CHANGES = ["Fixed a crash when the input held a byte order mark.", "Added a way to set the retry delay per call.",
           "The default buffer is now larger, which makes big inputs faster.", "Fixed a rare hang when two callers closed at once.",
           "Added support for a newer runtime and dropped the oldest one we supported.",
           "Error messages now say which field failed and why.", "Fixed output that came out in the wrong order on some systems.",
           "Added a command line flag to print the version and exit.", "Cleaned up how temporary files are removed on exit.",
           "Reading a file with a very long first line no longer uses a lot of memory.",
           "Documented the limits of the cache and what happens when it is full.",
           "Fixed an off-by-one error when a window ended exactly on a boundary.",
           "Added a hook that runs after each item is processed.", "Sped up start-up by loading rarely used parts on demand.",
           "Fixed a typo in a log message that made it hard to search for.",
           "Tests now run in a random order to catch hidden dependencies between them.",
           "The package no longer prints to standard output when it is used as a library.",
           "Fixed a case where a path with spaces was split in two.", "Added an option to keep going after the first error."]
COMPAT = ["Works alongside projects under the GPL-3.0-or-later and other copyleft licences without any special setup.",
          "The reference implementation of this format is licensed under the MPL-2.0; this package is a separate rewrite.",
          "Examples in the docs are adapted from an Apache-2.0 sample project and are marked as such."]


def package_table(rng):
    names = []
    for pre in rng.shuffled(PRE):
        for suf in rng.shuffled(SUF)[:3]:
            names.append(pre + suf)
    names = rng.shuffled(names)[:COUNT]
    kinds = [("single", s) for s in SINGLE] + [("dual", d) for d in DUAL]
    assert len(kinds) == COUNT, len(kinds)
    kinds = rng.shuffled(kinds)
    rows = []
    for name, (shape, lic) in zip(sorted(names), kinds):
        ids = [lic] if shape == "single" else list(lic)
        version = f"{rng.between(1, 4)}.{rng.between(6, 18)}.{rng.between(1, 9)}"
        spdx = " OR ".join(sorted(ids))
        allowed = any(i in ALLOWED for i in ids)
        rows.append(dict(name=name, ids=ids, spdx=spdx, version=version, allowed=allowed, compat=rng.chance(1, 6)
                         and all(i in ALLOWED for i in ids)))
    return rows


def bump(version, rng):
    major, minor, patch = (int(x) for x in version.split("."))
    return f"{major}.{minor + 1}.0" if rng.chance(1, 2) else f"{major}.{minor}.{patch + 1}"


def changelog(rng, row):
    out = ["# Changelog\n", "All notable changes to this package are listed here, newest first.\n"]
    major, minor, patch = (int(x) for x in row["version"].split("."))
    out.append(f"## {bump(row['version'], rng)} (unreleased)\n")
    out += [f"- {c}" for c in rng.shuffled(CHANGES)[:2]]
    out.append("")
    year, month = rng.between(2022, 2026), rng.between(1, 12)
    for i in range(30):
        if patch > 0:
            version, patch = f"{major}.{minor}.{patch}", patch - 1
        elif minor > 0:
            version, minor, patch = f"{major}.{minor}.0", minor - 1, rng.between(0, 6)
        elif major > 0:
            version, major, minor, patch = f"{major}.0.0", major - 1, rng.between(1, 9), rng.between(0, 6)
        else:
            version = "0.0.1"
        if i == 0:
            version = row["version"]
        out.append(f"## {version} - {year}-{month:02d}-{rng.between(1, 28):02d}\n")
        out += [f"- {c}" for c in rng.shuffled(CHANGES)[:rng.between(2, 4)]]
        out.append("")
        month -= 1
        if month == 0:
            month, year = 12, year - 1
        if len("\n".join(out)) >= 4300 or version == "0.0.1":
            break
    text = "\n".join(out) + "\n"
    assert len(text) >= 4000, (row["name"], len(text))
    return text


def readme(rng, row):
    parts = [f"# {row['name']}\n", rng.pick(BLURBS) + "\n", "## Install\n", f"    pip install {row['name']}\n", "## Use\n",
             f"    import {row['name']}\n    {row['name']}.run(source, strict=True)\n"]
    if row["compat"]:
        parts.append(rng.pick(COMPAT) + "\n")
    parts.append("## Licence\n")
    parts.append("The licence terms are in the files shipped beside this README.\n" if len(row["ids"]) == 1 else
                 "Use is allowed under either of the two licences shipped beside this README, at your option.\n")
    return "\n".join(parts)


def metadata(rng, row):
    return (f"Metadata-Version: 2.1\nName: {row['name']}\nVersion: {row['version']}\nSummary: {rng.pick(BLURBS)}\n"
            f"Home-page: https://example.org/{row['name']}\nAuthor: {rng.pick(HOLDERS)}\nRequires-Python: >=3.8\n")


ALLOWED_DOC = """# Allowed licences

We allow a third-party package in `vendor/` when its licence is on this list. Licences are named by their SPDX identifier.

| Identifier | Licence | Allowed |
| --- | --- | --- |
| `MIT` | MIT License | yes |
| `BSD-3-Clause` | BSD 3-Clause License | yes |
| `ISC` | ISC License | yes |
| `Apache-2.0` | Apache License, Version 2.0 | yes |
| `GPL-3.0-or-later` | GNU General Public License, version 3 or any later version | no |
| `MPL-2.0` | Mozilla Public License, version 2.0 | no |

A package that ships two licences, so that its users may pick either, is written as the two identifiers in alphabetical
order joined by ` OR `, such as `Apache-2.0 OR MIT`. It is allowed when at least one of its two licences is allowed.

The licence a package ships is the one its licence file holds. A licence named only in a README, a changelog or a
metadata field is not the package's licence. A package's version is the one its `METADATA` file states.
"""

BRIEF = ("vendor/ holds the third-party packages we ship, one folder each, and ALLOWED_LICENSES.md says which licences we allow. "
         "Write LICENCES.json in the repository root: an object with two keys. \"packages\" is a list with one object per package "
         "folder, each exactly {\"package\": the folder name, \"version\": the version its METADATA file states, \"spdx\": the "
         "SPDX identifier of the licence it ships (two identifiers joined by \" OR \" for a package that ships two licences, as "
         "ALLOWED_LICENSES.md explains)}. \"not_allowed\" is the list of folder names of the packages that our policy does not "
         "allow.")


def main():
    for name in ("repo", "solution", "right", "wrong"):
        shutil.rmtree(HERE / name, ignore_errors=True)
    rng = Rng(SEED)
    rows = package_table(rng)
    for row in rows:
        folder = HERE / "repo" / "vendor" / row["name"]
        year, holder = rng.between(2016, 2025), rng.pick(HOLDERS)
        blurb = rng.pick(BLURBS)
        if len(row["ids"]) == 1:
            file, text = TEXTS[row["ids"][0]]
            write(folder / file, text.format(year=year, holder=holder, name=row["name"], summary=blurb))
        else:
            for lic in row["ids"]:
                text = TEXTS[lic][1]
                write(folder / DUAL_FILE[lic], text.format(year=year, holder=holder, name=row["name"], summary=blurb))
        write(folder / "METADATA", metadata(rng, row))
        write(folder / "README.md", readme(rng, row))
        write(folder / "CHANGELOG.md", changelog(rng, row))
    write(HERE / "repo" / "ALLOWED_LICENSES.md", ALLOWED_DOC)

    packages = [{"package": r["name"], "version": r["version"], "spdx": r["spdx"]} for r in rows]
    refused = [r["name"] for r in rows if not r["allowed"]]
    answer = {"packages": packages, "not_allowed": refused}

    def dump(data):
        return json.dumps(data, indent=2) + "\n"

    write(HERE / "solution" / "LICENCES.json", dump(answer))
    write(HERE / "facts.py", '"""The expected version and licence of each package, written by generate.py."""\nPACKAGES = '
          + json.dumps({r["name"]: [r["version"], r["spdx"]] for r in rows}, indent=4) + "\nNOT_ALLOWED = "
          + json.dumps(refused, indent=4) + "\n")

    def variant(folder, data, expect=None):
        write(HERE / folder / "LICENCES.json", dump(data))
        if expect:
            write(HERE / folder / "expect.txt", expect + "\n")

    def changed(edit):
        items = [dict(p) for p in packages]
        edit(items)
        return dict(answer, packages=items)

    dual = [n for n, r in enumerate(rows) if len(r["ids"]) == 2]
    both_refused = next(n for n in dual if not rows[n]["allowed"])
    mixed = next(n for n in dual if rows[n]["allowed"] and any(i not in ALLOWED for i in rows[n]["ids"]))

    variant("right/another-order-and-the-dual-ids-swapped", {
        "not_allowed": list(reversed(refused)),
        "packages": [dict(p, spdx=" OR ".join(reversed(p["spdx"].split(" OR ")))) for p in reversed(packages)]})

    def changelog_version(items):
        for n in (4, 17, 33):
            items[n]["version"] = bump(items[n]["version"], Rng(n))
    variant("wrong/versions-from-the-changelog", changed(changelog_version), f"{rows[4]['name']} version is")

    def one_id(items):
        items[dual[0]]["spdx"] = items[dual[0]]["spdx"].split(" OR ")[0]
    variant("wrong/a-dual-licence-counted-once", changed(one_id), f"{rows[dual[0]]['name']} spdx is {packages[dual[0]]['spdx'].split(' OR ')[0]}")

    variant("wrong/a-refused-package-missing-from-the-list", dict(answer, not_allowed=refused[1:]), f"missing {refused[0]}")
    variant("wrong/the-or-rule-ignored", dict(answer, not_allowed=refused + [rows[mixed]["name"]]),
            f"{rows[mixed]['name']} should not be listed")
    variant("wrong/a-both-refused-dual-left-off-the-list", dict(answer, not_allowed=[r for r in refused if r != rows[both_refused]["name"]]),
            f"missing {rows[both_refused]['name']}")
    compat = next(n for n, r in enumerate(rows) if r["compat"])
    variant("wrong/a-readme-mention-treated-as-the-licence", dict(answer, not_allowed=refused + [rows[compat]["name"]]),
            f"{rows[compat]['name']} should not be listed")

    def only_version(items):
        gpl = next(n for n, r in enumerate(rows) if r["ids"] == ["GPL-3.0-or-later"])
        items[gpl]["spdx"] = "GPL-3.0-only"
    variant("wrong/gpl-given-as-only", changed(only_version), "spdx is GPL-3.0-only")
    variant("wrong/a-package-left-out", dict(answer, packages=packages[:12] + packages[13:]), f"missing {packages[12]['package']}")

    (HERE / "task.json").write_text(json.dumps({"class": "research", "revision": 1, "brief": BRIEF}, indent=2) + "\n",
                                     encoding="utf-8")


if __name__ == "__main__":
    main()
