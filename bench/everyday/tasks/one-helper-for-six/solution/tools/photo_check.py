"""Looks through a folder of new pictures before they go to the server (docs/data.md).

    python3 tools/photo_check.py ~/Pictures/2026-05 [--data data]
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cairn import load  # noqa: E402
from cairn.photos import NAME_LENGTH, file_name  # noqa: E402
from cairn.shared.slugs import slug  # noqa: E402

FROM_A_CAMERA = re.compile(r"(IMG_|DSC|PXL_|P\d{7})", re.IGNORECASE)


def main():
    parser = argparse.ArgumentParser(description="Compares a folder of pictures with data/photos.csv.")
    parser.add_argument("folder")
    parser.add_argument("--data", default=str(ROOT / "data"))
    options = parser.parse_args()
    pictures = sorted(path.name for path in Path(options.folder).iterdir() if path.suffix.lower() in (".jpg", ".jpeg"))
    expected = [file_name(photo) for photo in load.read_photos(Path(options.data) / "photos.csv")]
    for name in pictures:
        stem = Path(name).stem
        better = slug(stem, NAME_LENGTH)
        if name not in expected and not FROM_A_CAMERA.match(name) and better != stem:
            print(f"{name}: call it {better or 'something with letters'}.jpg")
    missing = [name for name in expected if name not in pictures]
    print(f"{len(expected) - len(missing)} of {len(expected)} photos are here")
    for name in missing[:20]:
        print(f"  missing: {name}")


if __name__ == "__main__":
    main()
