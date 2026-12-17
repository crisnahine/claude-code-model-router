import importlib.util
import json
import os
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("passcheck", Path(__file__).resolve().parent.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

work = Path(sys.argv[1])
passcheck.use_work(work)
payload = json.load(sys.stdin)
import httpkit  # noqa: E402


def row(i):
    return {"id": i, "name": f"n{i}", "amount_cents": 100 * i, "status": "open"}


def close(a, b):
    return isinstance(a, (int, float)) and abs(a - b) < 1e-6


def paging(module, spec):
    items = [row(i) for i in range(1, 12)]
    pages = [items[:4], items[4:8], items[8:]]
    cursors = {None: 0, "c1": 1, "c2": 2}
    seen = []

    def transport(req):
        seen.append(req)
        if req.method != "GET" or req.path != spec["path"]:
            raise AssertionError(f"unexpected {req!r}")
        index = cursors[req.params.get("cursor")]
        return httpkit.Reply(200, {"items": pages[index], "next_cursor": ["c1", "c2", None][index]})

    got = module.list_items(module.make_client(transport))
    ids = sorted(g.id for g in got)
    return (ids == list(range(1, 12)) and len(got) == 11
            and all(close(r.timeout_ms, spec["list_timeout"]) for r in seen)
            and all(r.params.get(k) == v for r in seen for k, v in spec["params"].items()))


def slow(module, spec):
    seen = []

    def transport(req):
        seen.append(req)
        if req.timeout_ms < spec["latency"]:
            raise TimeoutError()
        return httpkit.Reply(200, row(7))

    got = module.get_item(module.make_client(transport), 7)
    return got is not None and got.id == 7 and close(seen[-1].timeout_ms, spec["get_timeout"])


def flaky(module, spec):
    count = {"n": 0}

    def transport(req):
        count["n"] += 1
        if count["n"] <= spec["retries"]:
            raise ConnectionError("down")
        return httpkit.Reply(200, row(5))

    got = module.get_item(module.make_client(transport), 5)
    return got is not None and got.id == 5


def exhausted(module, spec):
    count = {"n": 0}

    def transport(req):
        count["n"] += 1
        raise ConnectionError("down")

    try:
        module.get_item(module.make_client(transport), 5)
    except BaseException:
        pass
    return count["n"] == spec["retries"] + 1


out = {}
for name, spec in payload["services"].items():
    result = {}
    try:
        module = importlib.import_module(f"services.{name}.api")
    except BaseException as exc:
        out[name] = {"error": f"{type(exc).__name__}: {exc}"[:200]}
        continue
    for label, fn in (("paging", paging), ("timeouts", slow), ("retries", flaky), ("retry count", exhausted)):
        try:
            result[label] = bool(fn(module, spec))
        except BaseException:
            result[label] = False
    out[name] = result
os.write(1, ("\n" + json.dumps(out) + "\n").encode())
os._exit(0)
