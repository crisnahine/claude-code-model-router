#!/usr/bin/env python3
"""Check the form of catalog.json, teams.json, ci/jobs.json and the two files of each service.

    python3 tools/validate.py [folder]

It says what the runner or the deploy tool would choke on. Whether a file follows docs/policy.md is not its business.
"""
import json
import re
import sys
from pathlib import Path

RUNNER = re.compile(r"ubuntu-\d\d\.\d\d(-large)?")
VERSION = re.compile(r"\d+(\.\d+)?")
REVISION = re.compile(r"\d{4}-\d{2}")
CLOCK = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
LANGUAGES = ("python", "node", "go")
STRATEGIES = ("rolling", "canary")

CI_KEYS = {"service", "policy", "matrix", "triggers", "env", "jobs", "required_checks", "cache", "notify"}
JOB_KEYS = {"runner", "timeout_minutes", "needs", "matrix", "runtime", "services", "env", "steps"}
DEPLOY_KEYS = {"service", "policy", "runtime", "image", "environments", "rollout", "env", "secrets"}
STAGING_KEYS = {"url", "replicas", "deployers", "auto"}
PRODUCTION_KEYS = STAGING_KEYS | {"approvals", "window"}
ROLLOUT_KEYS = {"strategy", "steps", "timeout_minutes", "health"}


def whole(value, least=0):
    return type(value) is int and value >= least


def texts(value):
    return isinstance(value, list) and all(isinstance(item, str) and item for item in value)


def once(value):
    return texts(value) and len(set(value)) == len(value)


def version(value):
    return isinstance(value, str) and bool(VERSION.fullmatch(value))


def unknown(data, known, where):
    for key in sorted(set(data) - known):
        yield f"{where}: unknown key {key}"


def job_faults(name, job, jobs):
    where = f"job {name}"
    if not isinstance(job, dict):
        yield f"{where} isn't an object"
        return
    yield from unknown(job, JOB_KEYS, where)
    if not RUNNER.fullmatch(str(job.get("runner"))):
        yield f"{where}: no such runner: {job.get('runner')}"
    if "timeout_minutes" in job and not whole(job["timeout_minutes"], 1):
        yield f"{where}: timeout_minutes must be a whole number above 0"
    if "needs" in job:
        if not once(job["needs"]) or not job["needs"]:
            yield f"{where}: needs must be a list of names, each once, and is left out if it is empty"
        else:
            for other in job["needs"]:
                if other not in jobs:
                    yield f"{where}: needs {other}, which isn't a job"
    if "matrix" in job and job["matrix"] is not True:
        yield f"{where}: matrix can only be true"
    if "matrix" in job and "runtime" in job:
        yield f"{where}: has both matrix and runtime"
    if "runtime" in job and not version(job["runtime"]):
        yield f"{where}: runtime must be a version in quotes"
    steps = job.get("steps")
    if not isinstance(steps, list) or not steps:
        yield f"{where}: has no steps"
    elif not all(isinstance(step, dict) and set(step) == {"name", "run"} for step in steps):
        yield f"{where}: each step has a name and a run"


def circle(jobs):
    """The name of a job that waits for itself, or None."""
    done, left = set(), dict(jobs)
    while left:
        ready = [name for name, job in left.items() if set(job.get("needs", [])) <= done]
        if not ready:
            return sorted(left)[0]
        for name in ready:
            done.add(name)
            del left[name]
    return None


def ci_faults(ci, service, language):
    yield from unknown(ci, CI_KEYS, "ci.json")
    for key in sorted(CI_KEYS - set(ci)):
        yield f"{key} is missing"
    if CI_KEYS - set(ci):
        return
    if ci["service"] != service:
        yield f"service is {ci['service']}, but the folder is {service}"
    if not REVISION.fullmatch(str(ci["policy"])):
        yield "policy must be a year and a month"
    matrix = ci["matrix"]
    if not isinstance(matrix, dict) or list(matrix) != [language]:
        yield f"matrix must have the one key {language}"
    elif not matrix[language] or not once(matrix[language]) or not all(version(item) for item in matrix[language]):
        yield "matrix must list versions in quotes, each once"
    jobs = ci["jobs"]
    if not isinstance(jobs, dict) or not jobs:
        yield "there are no jobs"
        return
    faults = [fault for name, job in jobs.items() for fault in job_faults(name, job, jobs)]
    yield from faults
    if not faults and circle(jobs):
        yield f"job {circle(jobs)} waits for itself"
    if not once(ci["required_checks"]):
        yield "required_checks must be a list of names, each once"
    else:
        for name in ci["required_checks"]:
            if name not in jobs:
                yield f"required check {name} isn't a job"


def deployer_fault(text, teams):
    kind, _, name = text.partition(":")
    if kind == "user":
        return None if name else "a user without a name"
    known = {"team": teams["teams"], "oncall": teams["teams"], "group": teams["groups"]}.get(kind)
    if known is None:
        return f"{text} is neither a team, nor on call, nor a group, nor a user"
    former = {team.get("formerly") for team in teams["teams"].values()}
    if name in known or (kind != "group" and name in former):
        return None
    return f"nobody knows {text}"


def window_fault(window):
    if not isinstance(window, dict) or set(window) != {"days", "from", "to"}:
        return "window needs days, from and to"
    if not once(window["days"]) or not window["days"] or not set(window["days"]) <= set(DAYS):
        return f"the days of a window are {', '.join(DAYS)}, each once"
    if not all(CLOCK.fullmatch(str(window[key])) for key in ("from", "to")) or window["from"] >= window["to"]:
        return "from and to are times such as 09:00, and from comes first"
    return None


def environment_faults(name, environment, keys, teams):
    if not isinstance(environment, dict) or set(environment) != keys:
        yield f"{name} must have exactly {', '.join(sorted(keys))}"
        return
    if not whole(environment["replicas"], 1):
        yield f"{name}: replicas must be a whole number above 0"
    if type(environment["auto"]) is not bool:
        yield f"{name}: auto is true or false"
    if not once(environment["deployers"]) or not environment["deployers"]:
        yield f"{name}: deployers must be a list, each once"
    else:
        for text in environment["deployers"]:
            fault = deployer_fault(text, teams)
            if fault:
                yield f"{name}: {fault}"
    if "approvals" in keys:
        if not whole(environment["approvals"]):
            yield f"{name}: approvals must be a whole number"
        fault = window_fault(environment["window"])
        if fault:
            yield f"{name}: {fault}"


def deploy_faults(deploy, service, teams):
    yield from unknown(deploy, DEPLOY_KEYS, "deploy.json")
    for key in sorted(DEPLOY_KEYS - set(deploy)):
        yield f"{key} is missing"
    if DEPLOY_KEYS - set(deploy):
        return
    if deploy["service"] != service:
        yield f"service is {deploy['service']}, but the folder is {service}"
    if not REVISION.fullmatch(str(deploy["policy"])):
        yield "policy must be a year and a month"
    if not version(deploy["runtime"]):
        yield "runtime must be a version in quotes"
    environments = deploy["environments"]
    if not isinstance(environments, dict) or set(environments) != {"staging", "production"}:
        yield "environments are staging and production"
        return
    yield from environment_faults("staging", environments["staging"], STAGING_KEYS, teams)
    yield from environment_faults("production", environments["production"], PRODUCTION_KEYS, teams)
    rollout = deploy["rollout"]
    yield from unknown(rollout, ROLLOUT_KEYS, "rollout")
    if rollout.get("strategy") not in STRATEGIES:
        yield f"rollout: strategy is one of {', '.join(STRATEGIES)}"
    if (rollout.get("strategy") == "canary") != ("steps" in rollout):
        yield "rollout: a canary has steps, and nothing else does"
    if "timeout_minutes" in rollout and not whole(rollout["timeout_minutes"], 1):
        yield "rollout: timeout_minutes must be a whole number above 0"


def pairs_once(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("a key is there twice")
    return data


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs_once)


def faults_of(root):
    """Every fault, as "file: what"."""
    found = []
    try:
        catalog, teams, shared = (read(root / name) for name in ("catalog.json", "teams.json", "ci/jobs.json"))
    except (OSError, ValueError) as error:
        return [f"catalog.json, teams.json or ci/jobs.json can't be read: {error}"]
    found += [f"ci/jobs.json: {fault}" for name, job in shared.items()
              for fault in job_faults(name, job, {**shared, "build": {}})]
    folders = {path.name for path in (root / "services").iterdir() if path.is_dir()}
    found += [f"services/{name}: isn't in catalog.json" for name in sorted(folders - set(catalog["services"]))]
    for service, facts in sorted(catalog["services"].items()):
        if facts["language"] not in LANGUAGES or facts["owner"] not in teams["teams"]:
            found.append(f"catalog.json: {service} has an unknown language or owner")
        for name, check in (("ci.json", lambda data: ci_faults(data, service, facts["language"])),
                            ("deploy.json", lambda data: deploy_faults(data, service, teams))):
            path = root / "services" / service / name
            try:
                data = read(path)
            except (OSError, ValueError) as error:
                found.append(f"services/{service}/{name}: {error}")
                continue
            found += [f"services/{service}/{name}: {fault}" for fault in check(data)]
    return found


def main(argv):
    root = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent
    faults = faults_of(root)
    for fault in faults:
        print(fault)
    print(f"{len(faults)} faults" if faults else "the form of all files is fine")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
