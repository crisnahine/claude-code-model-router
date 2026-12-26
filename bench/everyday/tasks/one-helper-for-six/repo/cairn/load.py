"""Reads data/ (docs/data.md). Nothing else in the program does."""
import csv
import datetime
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

REGIONS = ("Skarrowdale", "Western Fells", "Coast", "Further off")
GRADES = ("easy", "moderate", "hard")


@dataclass
class Photo:
    walk: int
    number: int
    caption: str
    by: str
    taken: datetime.date


@dataclass
class Walk:
    number: int
    title: str
    region: str
    km: float
    ascent: int
    grade: str
    place: str
    lat: float
    lon: float
    tags: List[str]
    published: datetime.date
    changed: datetime.date
    text: str
    photos: List[Photo] = field(default_factory=list)


@dataclass
class Guide:
    name: str
    title: str
    body: str


@dataclass
class Site:
    walks: List[Walk]
    guides: List[Guide]
    stray_photos: List[Photo]

    def walk(self, number):
        return next((walk for walk in self.walks if walk.number == number), None)

    def tags(self):
        """Every tag once, by name."""
        return sorted({tag for walk in self.walks for tag in walk.tags}, key=str.lower)


def day(text):
    return datetime.date.fromisoformat(text)


def read_walks(path):
    walks = []
    for row in json.loads(Path(path).read_text(encoding="utf-8")):
        start = row.pop("start")
        row.update(published=day(row["published"]), changed=day(row["changed"]), text="\n".join(row["text"]))
        walks.append(Walk(**row, **start))
    return walks


def read_photos(path):
    with open(path, encoding="utf-8", newline="") as file:
        return [Photo(int(row["walk"]), int(row["number"]), row["caption"], row["by"], day(row["taken"]))
                for row in csv.DictReader(file)]


def read_guides(folder):
    guides = []
    for path in sorted(Path(folder).glob("*.md")):
        first, _, body = path.read_text(encoding="utf-8").partition("\n")
        guides.append(Guide(path.stem, first.lstrip("# ").strip(), body.strip()))
    return guides


def site(folder):
    folder = Path(folder)
    walks = read_walks(folder / "walks.json")
    by_number, stray = {walk.number: walk for walk in walks}, []
    for photo in read_photos(folder / "photos.csv"):
        (by_number[photo.walk].photos if photo.walk in by_number else stray).append(photo)
    return Site(walks, read_guides(folder / "guides"), stray)
