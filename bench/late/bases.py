"""The project and the two base conversations. After each prompt of a base its whole folder (files and conversation) is saved, so a stop goes on with the next prompt
and every copy starts from the same state. state.json is written last: what it doesn't name isn't there."""
import hashlib, json, os, shutil
from pathlib import Path

import conf


def home(base: str) -> Path:
    return conf.OUT / "bases" / base


def state(base: str) -> dict:
    """The prompts a base has had, each with its size, session, price and time, and the hash of what was saved after the last."""
    file = home(base) / "state.json"
    return json.loads(file.read_text()) if file.is_file() else {"prompts": [], "hash": None}


def saved(base: str) -> Path:
    return home(base) / f"after-{len(state(base)['prompts'])}"


def size(base: str) -> int:
    """The tokens the conversation holds after its last prompt."""
    had = state(base)["prompts"]
    return had[-1]["size"] if had else 0


def next_prompt(base: str):
    """What the base still has to be asked: a task, None when it is whole, False when it is too short and the list is empty."""
    had, first = [p["task"] for p in state(base)["prompts"]], conf.BASES[base]
    if len(had) < len(first):
        return first[len(had)]
    if size(base) >= conf.LEAST:
        return None
    return next((t for t in conf.THEN if t not in had), False)


def digest(folder: Path) -> str:
    out = hashlib.sha256()
    for p in sorted(p for p in folder.rglob("*") if p.is_file() or p.is_symlink()):
        out.update(p.relative_to(folder).as_posix().encode() + b"\0" + (os.readlink(p).encode() if p.is_symlink() else p.read_bytes()) + b"\0")
    return out.hexdigest()[:16]


def _copy(source: Path, target: Path) -> None:
    import run
    shutil.copytree(source, target, symlinks=True, ignore=lambda d, names: [*run._uncopyable(d, names), *(n for n in names if n == ".credentials.json")])


def clear(base: str) -> None:
    import run
    if conf.place(base).exists():
        run.remove_tree(conf.place(base))


def lay(base: str) -> Path:
    """The base's folder as it was saved, and nothing else in it: what an earlier copy left is gone first."""
    import run
    run.runs_folder()  # private to this user
    clear(base)
    to, now = conf.place(base), state(base)
    if not now["prompts"]:
        to.mkdir(parents=True)
        _copy(conf.TREE / "project", to / "work")
    else:
        _copy(saved(base), to)
        if digest(to) != now["hash"]:
            raise SystemExit(f"base {base} isn't as it was saved: {saved(base)}")
    return to


def save(base: str, entry: dict) -> None:
    """What the prompt left, as the state that comes next."""
    now, before = state(base), saved(base)
    new = home(base) / f"after-{len(now['prompts']) + 1}"
    shutil.rmtree(new, ignore_errors=True)  # of a save that a kill cut short
    home(base).mkdir(parents=True, exist_ok=True)
    _copy(conf.place(base), new)
    file = home(base) / "state.new"
    file.write_text(json.dumps({"prompts": [*now["prompts"], entry], "hash": digest(new)}, indent=1))
    os.replace(file, home(base) / "state.json")
    shutil.rmtree(before, ignore_errors=True)


def outside(base: str, folder: str) -> list:
    """What differs from the saved base beside the task's own folder: a file a run changed, added or removed where it had no work to do."""
    def files(top: Path) -> dict:
        return {p.relative_to(top).as_posix(): p for p in top.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.relative_to(top).parts[0] != folder}
    before, after = files(saved(base) / "work"), files(conf.place(base) / "work")
    return sorted([p for p in before if p not in after] + [p for p in after if p not in before or before[p].read_bytes() != after[p].read_bytes()])


def build_project(to: Path) -> None:
    """One project with every task's files in a folder of its own, from the frozen tasks."""
    for name, t in {**conf.FIRST, **conf.LATE}.items():
        shutil.copytree(conf.TREE / "bench/tasks" / name / "repo", to / t["folder"], ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    name, inside = conf.HALVED
    for p in sorted((to / conf.FIRST[name]["folder"] / inside).iterdir())[1::2]:
        shutil.rmtree(p)
