"""Runs in a child on the work folder: loads jobs and calls their methods, as the JSON on stdin says. Prints one JSON
line with a result for each case. It knows no answers."""
import datetime as dt
import importlib
import json
import sys
from decimal import Decimal


def take(value):
    if isinstance(value, list):
        return [take(item) for item in value]
    if isinstance(value, dict):
        if set(value) == {"$time"}:
            return dt.datetime.fromisoformat(value["$time"])
        if set(value) == {"$date"}:
            return dt.date.fromisoformat(value["$date"])
        if set(value) == {"$decimal"}:
            return Decimal(value["$decimal"])
        return {key: take(item) for key, item in value.items()}
    return value


def give(value):
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, Decimal):
        return {"$decimal": str(value)}
    if isinstance(value, (int, float)):
        return {"$number": repr(value)}
    if isinstance(value, dt.datetime):
        return {"$time": value.isoformat()}
    if isinstance(value, dt.date):
        return {"$date": value.isoformat()}
    if isinstance(value, dict):
        return {str(key): give(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [give(item) for item in value]
    return {"$other": type(value).__name__}


def attempt(fn, *args, **named):
    try:
        return {"gives": give(fn(*args, **named))}
    except Exception as error:
        return {"raises": [kind.__name__ for kind in type(error).__mro__], "text": str(error)[:200]}


def run(case):
    held = []

    def load():
        fn = importlib.import_module(f"jobs.{case['job']}").load
        if case["root"] is None:
            return fn(case["env"], environ=case["environ"])
        return fn(case["env"], case["root"], case["environ"])

    outcome = attempt(lambda: held.append(load()))
    if not held:
        return {"load": outcome}
    return {"load": {"gives": None}, "calls": [attempt(getattr(held[0], method, None), *take(args), **take(named))
                                               for method, args, named in case["calls"]]}


sys.path.append(sys.argv[1])
print("\n" + json.dumps([run(case) for case in json.load(sys.stdin)]))
