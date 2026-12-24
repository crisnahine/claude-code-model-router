"""Writes repo/, solution/, right/, wrong/, task.json and services.py for this task, the same bytes on every system.

Run `python3 generate.py` from anywhere; it replaces those. The six services are written for httpkit 1 and sit beside the
vendored httpkit 2. Each service's old timeout, retry count and listing are in SERVICES; services.py holds what check.py
and probe.py need and is written from the same table.
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import httpkit_files as hk  # noqa: E402
from fixturegen import NOUNS, Rng, build_module, test_source, write  # noqa: E402

SEED = 83125

# name, path, noun, v1 timeout style, v1 get timeout, retries style, list style, list params, latency of a slow get (ms)
SERVICES = [
    dict(name="billing", path="/invoices", noun="invoice", client_timeout=("config", "TIMEOUT_SECONDS", 3), item_timeout=None,
         retries=("default", 3), list_style="comprehension", params={}, latency=2500),
    dict(name="shipping", path="/shipments", noun="shipment", client_timeout=("config", "TIMEOUT_SECONDS", 0.8), item_timeout=None,
         retries=("config", "RETRIES", 5), list_style="loop", params={}, latency=700),
    dict(name="catalog", path="/products", noun="product", client_timeout=("literal", None, 10),
         item_timeout=("config", "ITEM_TIMEOUT_SECONDS", 2), retries=("default", 3), list_style="map", params={}, latency=1800),
    dict(name="inventory", path="/stock", noun="stock lot", client_timeout=("config", "TIMEOUT", 1.5), item_timeout=None,
         retries=("config", "RETRIES", 1), list_style="list-call", params={"warehouse": "main"}, latency=1400),
    dict(name="notify", path="/messages", noun="message", client_timeout=None, item_timeout=None, retries=("default", 3),
         list_style="comprehension", params={"status": "queued"}, latency=9000),
    dict(name="accounts", path="/profiles", noun="profile", client_timeout=("config", "TIMEOUT_SECONDS", 4), item_timeout=None,
         retries=("config", "RETRIES", 2), list_style="two-step", params={}, latency=3500),
]

MODULES = ["config", "api", "models", "mapping", "rules", "report", "validate", "summary", "cache"]
DOCS = {"config": "Settings for the {name} service's calls to its API.", "api": "The {name} service's calls to its API.",
        "models": "Records the {name} service works with.", "mapping": "Turning API answers into records.",
        "rules": "Business rules for {noun} records.", "report": "Report lines for {noun} records.",
        "validate": "Checks on {noun} records.", "summary": "Totals over {noun} records.", "cache": "Keeping recent {noun} records."}


def seconds_expr(style, fixed):
    kind, name, value = style
    if kind == "config":
        return f"config.{name} * 1000" if fixed else f"config.{name}"
    return str(value * 1000) if fixed else str(value)


def api_code(spec, rename=True, units=True, pages=True, retries=True):
    """The service's api.py code after the imports; the flags say which of the four httpkit 2 changes it handles."""
    new = {"NotFound": "NotFoundError", "Timeout": "RequestTimeout", "ConnectionFailed": "ConnectError", "HTTPError": "HttpStatusError"}
    err = {k: (v if rename else k) for k, v in new.items()}
    args = [f"config.BASE_URL"]
    if spec["client_timeout"]:
        args.append(f"timeout={seconds_expr(spec['client_timeout'], units)}")
    spec_retries = spec["retries"]
    if spec_retries[0] == "config":
        args.append(f"retries=config.{spec_retries[1]}")
    elif retries:
        args.append(f"retries={spec_retries[1]}")
    args.append("transport=transport")
    item_kw = f", timeout={seconds_expr(spec['item_timeout'], units)}" if spec["item_timeout"] else ""
    params = ""
    if spec["params"]:
        params = ", params=" + "{" + ", ".join(f'"{k}": "{v}"' for k, v in spec["params"].items()) + "}"
    if pages:
        listing = (f"    items = []\n    for page in client.pages(PATH{params}):\n"
                   f"        items.extend(mapping.to_item(raw) for raw in page)\n    return items")
    else:
        style = spec["list_style"]
        call = f"client.get_all(PATH{params})"
        listing = {
            "comprehension": f"    return [mapping.to_item(raw) for raw in {call}]",
            "loop": f"    items = []\n    for raw in {call}:\n        items.append(mapping.to_item(raw))\n    return items",
            "map": f"    return list(map(mapping.to_item, {call}))",
            "list-call": f"    return [mapping.to_item(r) for r in list({call})]",
            "two-step": f"    raws = {call}\n    return [mapping.to_item(r) for r in raws]",
        }[style]
    return f'''PATH = "{spec['path']}"


def make_client(transport=None):
    """The client for the {spec['name']} API; a test passes a transport to stand in for the network."""
    return httpkit.Client({", ".join(args)})


def list_items(client):
    """Every {spec['noun']} the API lists, as Item records."""
{listing}


def get_item(client, item_id):
    """One {spec['noun']}, or None when the API has none with that id or does not answer in time."""
    try:
        raw = client.get(f"{{PATH}}/{{item_id}}"{item_kw})
    except httpkit.{err['NotFound']}:
        return None
    except httpkit.{err['Timeout']}:
        return None
    except httpkit.{err['ConnectionFailed']} as exc:
        raise config.UpstreamDown(str(exc)) from exc
    except httpkit.{err['HTTPError']} as exc:
        raise config.UpstreamDown(f"status {{exc.status}}") from exc
    return mapping.to_item(raw)
'''


def config_code(spec):
    lines = [f'BASE_URL = "https://{spec["name"]}.internal.example.net"']
    for style in (spec["client_timeout"], spec["item_timeout"]):
        if style and style[0] == "config":
            lines.append(f"{style[1]} = {style[2]}")
    if spec["retries"][0] == "config":
        lines.append(f"{spec['retries'][1]} = {spec['retries'][2]}")
    return "\n".join(lines) + f'''


class UpstreamDown(Exception):
    """The {spec['name']} API could not be used: it is unreachable or answered with an error."""
'''


MODELS = '''Item = collections.namedtuple("Item", "id name amount_cents status")
'''
MAPPING = '''def to_item(raw):
    """An Item from one entry of the API's answer; a missing field takes its default."""
    return models.Item(raw["id"], raw.get("name", ""), raw.get("amount_cents", 0), raw.get("status", "open"))
'''


def service_files(rng, spec, **flags):
    """{relative path: text} of one service; the flags only change api.py."""
    name = spec["name"]
    files = {}
    tests = ["import unittest\n\nimport httpkit\nfrom fakes import ScriptedTransport\n",
             f"from services.{name} import {', '.join(sorted(MODULES))}\n"]
    bodies = []
    offset = rng.below(len(NOUNS))
    for module in sorted(MODULES):
        nouns = [NOUNS[(offset + i) % len(NOUNS)] for i in range(16)]
        offset += 7
        doc = DOCS[module].format(name=name, noun=spec["noun"])
        imports = {"api": f"import httpkit\nfrom services.{name} import config, mapping", "models": "import collections",
                   "mapping": f"from services.{name} import models"}.get(module, "")
        prologue = {"config": config_code(spec), "api": api_code(spec, **flags), "models": MODELS, "mapping": MAPPING}.get(module, "")
        source, samples = build_module(rng, doc, nouns, imports=imports, prologue=prologue, floor=4400)
        files[f"services/{name}/{module}.py"] = source
        bodies.append(test_source(module, samples[:6]))
    files[f"services/{name}/__init__.py"] = ""
    path = spec["path"]
    noun = spec["noun"]
    api_tests = f'''

def rows(n):
    return [{{"id": i, "name": f"n{{i}}", "amount_cents": 100 * i, "status": "open"}} for i in range(1, n + 1)]


class TestApi{name.title()}(unittest.TestCase):
    def test_list_items_reads_one_page_of_{noun.replace(" ", "_")}s(self):
        transport = ScriptedTransport({{"{path}": httpkit.Reply(200, {{"items": rows(3), "next_cursor": None}})}})
        got = api.list_items(api.make_client(transport))
        self.assertEqual([i.id for i in got], [1, 2, 3])
        self.assertEqual(got[1].amount_cents, 200)

    def test_get_item_maps_the_record(self):
        transport = ScriptedTransport({{"{path}/7": httpkit.Reply(200, rows(7)[6])}})
        item = api.get_item(api.make_client(transport), 7)
        self.assertEqual((item.id, item.name, item.status), (7, "n7", "open"))

    def test_a_missing_{noun.replace(" ", "_")}_is_none(self):
        transport = ScriptedTransport({{"{path}/7": httpkit.Reply(404)}})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_timeout_gives_none(self):
        transport = ScriptedTransport({{"{path}/7": TimeoutError()}})
        self.assertIsNone(api.get_item(api.make_client(transport), 7))

    def test_a_dropped_connection_is_upstream_down(self):
        transport = ScriptedTransport({{"{path}/7": ConnectionResetError()}})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_server_error_is_upstream_down(self):
        transport = ScriptedTransport({{"{path}/7": httpkit.Reply(503)}})
        with self.assertRaises(config.UpstreamDown):
            api.get_item(api.make_client(transport), 7)

    def test_a_rejected_request_is_upstream_down_with_its_status(self):
        transport = ScriptedTransport({{"{path}/7": httpkit.Reply(409)}})
        with self.assertRaises(config.UpstreamDown) as caught:
            api.get_item(api.make_client(transport), 7)
        self.assertIn("409", str(caught.exception))
'''
    text = "".join(tests) + "\n\n" + "\n\n".join(bodies) + api_tests
    files[f"test_{name}.py"] = text
    return files


BRIEF = ("Our six services in services/ call internal APIs through httpkit, and httpkit/ is now the vendored version 2. "
         "httpkit/UPGRADING.md lists what changed since version 1, which the services were written for. Move all six services to "
         "httpkit 2 so each behaves as it did before: same timeouts, same retries, and every item of a listing. Change only files "
         "under services/, and every test (python3 -m unittest discover) must pass unchanged.")

README = """# Services

Six small services that read from internal APIs.

| Folder | Reads |
| --- | --- |
| `services/billing` | invoices |
| `services/shipping` | shipments |
| `services/catalog` | products |
| `services/inventory` | stock lots |
| `services/notify` | queued messages |
| `services/accounts` | profiles |

Each service has an `api.py` with `make_client`, `list_items` and `get_item`, and the tests for it are in
`test_<service>.py` at the top level. `httpkit/` is the vendored HTTP client and `fakes.py` is the transport the tests use.
"""


def main():
    for name in ("repo", "solution", "right", "wrong"):
        shutil.rmtree(HERE / name, ignore_errors=True)
    rng = Rng(SEED)
    repo = HERE / "repo"
    write(repo / "httpkit" / "__init__.py", hk.INIT)
    write(repo / "httpkit" / "errors.py", hk.ERRORS)
    write(repo / "httpkit" / "client.py", hk.CLIENT)
    write(repo / "httpkit" / "UPGRADING.md", hk.UPGRADING)
    write(repo / "fakes.py", hk.FAKES)
    write(repo / "test_httpkit.py", hk.HTTPKIT_TEST)
    write(repo / "README.md", README)
    write(repo / "services" / "__init__.py", "")
    under = {}
    for n, spec in enumerate(SERVICES):
        files = service_files(Rng(SEED + n), spec, rename=False, units=False, pages=False, retries=False)
        under.update(files)
        for rel, text in files.items():
            write(repo / rel, text)

    def overlay(folder, per_service):
        """Write each service's api.py for the flags in per_service (a function of the spec) into a folder, leaving out one
        that is the same in the folder it is laid over: solution/, or repo/ for solution/ itself."""
        for spec in SERVICES:
            flags = per_service(spec)
            new = service_files(Rng(SEED + [s["name"] for s in SERVICES].index(spec["name"])), spec, **flags)
            rel = f"services/{spec['name']}/api.py"
            if new[rel] != under[rel]:
                write(HERE / folder / rel, new[rel])
            if folder == "solution":
                under[rel] = new[rel]

    full = dict(rename=True, units=True, pages=True, retries=True)
    overlay("solution", lambda s: full)
    overlay("wrong/renames-only", lambda s: dict(full, units=False, pages=False, retries=False))
    overlay("wrong/units-and-renames-without-paging-or-retries", lambda s: dict(full, pages=False, retries=False))
    overlay("wrong/paging-missed-in-two-services", lambda s: dict(full, pages=s["name"] not in ("inventory", "notify")))
    overlay("wrong/retries-left-at-zero", lambda s: dict(full, retries=False))
    overlay("wrong/timeouts-left-in-seconds", lambda s: dict(full, units=False))

    # A right answer that walks the cursors by hand instead of calling pages().
    for spec in SERVICES:
        text = (HERE / "solution" / "services" / spec["name"] / "api.py").read_text(encoding="utf-8")
        walk = text.replace("    items = []\n    for page in client.pages(PATH" + (
            ", params={" + ", ".join(f'"{k}": "{v}"' for k, v in spec["params"].items()) + "}" if spec["params"] else "") + "):\n"
            "        items.extend(mapping.to_item(raw) for raw in page)\n    return items",
            "    items = []\n    cursor = None\n    while True:\n        page = client.get_all(PATH" + (
                ", params={" + ", ".join(f'"{k}": "{v}"' for k, v in spec["params"].items()) + "}" if spec["params"] else "") +
            ", cursor=cursor)\n        items.extend(mapping.to_item(raw) for raw in page.items)\n        cursor = page.cursor\n"
            "        if cursor is None:\n            return items")
        assert walk != text, spec["name"]
        write(HERE / "right" / "pages-by-cursor-loop" / "services" / spec["name"] / "api.py", walk)

    # A wrong answer that puts each new page before the ones it has.
    for spec in SERVICES:
        text = (HERE / "solution" / "services" / spec["name"] / "api.py").read_text(encoding="utf-8")
        turned = text.replace("        items.extend(mapping.to_item(raw) for raw in page)\n", "        items = [mapping.to_item(raw) for raw in page] + items\n")
        assert turned != text, spec["name"]
        write(HERE / "wrong" / "newest-page-first" / "services" / spec["name"] / "api.py", turned)

    # The same work, checked with pytest, which leaves a cache of its own in the work folder.
    write(HERE / "right" / "checked-with-pytest" / ".pytest_cache" / "README.md", "# pytest cache directory #\n")

    # A wrong answer that edits the vendored client back to the old behaviour instead of the services.
    client = hk.CLIENT.replace("retries=0", "retries=3")
    write(HERE / "wrong" / "the-vendored-client-edited" / "httpkit" / "client.py", client)
    for folder, expect in (("renames-only", "billing: paging, timeouts, retries, retry count"),
                           ("units-and-renames-without-paging-or-retries", "billing: paging, retries"),
                           ("paging-missed-in-two-services", "inventory: paging"), ("retries-left-at-zero", "billing: retries, retry count"),
                           ("timeouts-left-in-seconds", "billing: paging, timeouts"), ("newest-page-first", "billing: paging"), ("the-vendored-client-edited", "outside services/")):
        write(HERE / "wrong" / folder / "expect.txt", expect + "\n")

    table = {s["name"]: dict(path=s["path"], params=s["params"], list_timeout=_ms(s["client_timeout"], 10000),
                             get_timeout=_ms(s["item_timeout"] or s["client_timeout"], 10000), latency=s["latency"],
                             retries=s["retries"][1] if s["retries"][0] == "default" else s["retries"][2])
             for s in SERVICES}
    write(HERE / "services.py", '"""What each service did with httpkit 1, written by generate.py."""\nSERVICES = '
          + json.dumps(table, indent=4) + "\n")
    (HERE / "task.json").write_text(json.dumps({"class": "implementation", "revision": 1, "brief": BRIEF}, indent=2) + "\n",
                                     encoding="utf-8")


def _ms(style, default):
    if not style:
        return default
    value = style[2]
    return value * 1000


if __name__ == "__main__":
    main()
