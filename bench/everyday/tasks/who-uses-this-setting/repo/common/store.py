"""The photo store: one folder for each customer, and in it for each photo the file and a JSON file about it."""
import json
import os
import time
import uuid
from pathlib import Path


class Store:
    def __init__(self, settings):
        self.root = Path(settings.get("store.root"))

    def add(self, customer: str, name: str, kind: str, content: bytes, source: str) -> str:
        """Keep a photo. Returns its id, such as "c1042/5f0c..."."""
        photo = f"{customer}/{uuid.uuid4().hex}"
        path = self.root / photo
        path.parent.mkdir(parents=True, exist_ok=True)
        about = {"name": name, "kind": kind, "bytes": len(content), "source": source, "added_at": time.time(), "ordered": False}
        # The file first: whoever sees the description can rely on the photo.
        partial = path.with_suffix(".part")
        partial.write_bytes(content)
        os.replace(partial, path.with_suffix(".bin"))
        path.with_suffix(".json").write_text(json.dumps(about), encoding="utf-8")
        return photo

    def path(self, photo: str) -> Path:
        return (self.root / photo).with_suffix(".bin")

    def size(self, photo: str) -> int:
        return self.path(photo).stat().st_size

    def about(self, photo: str) -> dict:
        return json.loads((self.root / photo).with_suffix(".json").read_text(encoding="utf-8"))

    def note(self, photo: str, **changes) -> None:
        about = {**self.about(photo), **changes}
        (self.root / photo).with_suffix(".json").write_text(json.dumps(about), encoding="utf-8")

    def photos(self, customer: str = "*"):
        """The ids of all photos, or of those of a customer, in no order that anybody should count on."""
        for path in self.root.glob(f"{customer}/*.json"):
            yield f"{path.parent.name}/{path.stem}"

    def remove(self, photo: str) -> None:
        for path in (self.root / photo).parent.glob(Path(photo).name + ".*"):
            path.unlink()
