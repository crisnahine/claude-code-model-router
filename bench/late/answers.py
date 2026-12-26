"""The answers that lie beside each task's check, for the proofs alone: its solution, other right ones and known wrong ones."""
import shutil
from pathlib import Path

import conf

APART = ("answer.txt", "remove.txt", "expect.txt")


def folder(name: str) -> Path:
    return conf.TREE / "bench/tasks" / name


def kinds(name: str, kind: str) -> list:
    return sorted(p.name for p in (folder(name) / kind).iterdir() if p.is_dir()) if (folder(name) / kind).is_dir() else []


def give(name: str, work: Path, kind: str = None, which: str = None) -> str:
    """Lays the solution over the task's files in `work`, then a right or a wrong answer over that, as the repository's own tests do. What a wrong one must fail with."""
    said = ""
    for top in [folder(name) / "solution"] + ([folder(name) / kind / which] if which else []):
        for gone in (top / "remove.txt").read_text(encoding="utf-8").split("\n") if (top / "remove.txt").is_file() else []:
            if gone.strip():
                (work / gone.strip()).unlink()
        for src in sorted(p for p in top.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            rel = src.relative_to(top)
            if rel.as_posix() not in APART:
                (work / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, work / rel)
        said = (top / "expect.txt").read_text(encoding="utf-8").strip() if (top / "expect.txt").is_file() else ""
    return said
