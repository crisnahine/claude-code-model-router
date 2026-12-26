#!/usr/bin/env python3
"""replay_uploads.py LOG CUSTOMER: sends photos to the intake again that it didn't take, as when it was down.

LOG is what import_folder.sh said about the folder of this customer. We send each photo that it calls refused, and count what
the intake says.
"""
import argparse
import sys
import urllib.error
import urllib.request
import uuid
from collections import Counter
from pathlib import Path

SIGN = "refused: "


def lost(lines):
    """The file of each upload that failed."""
    for line in lines:
        if line.startswith(SIGN):
            yield Path(line[len(SIGN):].rstrip("\n"))


def form(photo: Path) -> tuple:
    """The content type and the body of the form in which a photo goes to the intake."""
    boundary = uuid.uuid4().hex
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="album"\r\n\r\nstick\r\n'
            f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="{photo.name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n")
    return (f"multipart/form-data; boundary={boundary}",
            head.encode("utf-8") + photo.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8"))


def send(intake: str, customer: str, photo: Path) -> int:
    content_type, body = form(photo)
    request = urllib.request.Request(f"{intake}/photos", data=body, method="POST",
                                     headers={"X-Customer": customer, "Content-Type": content_type})
    try:
        with urllib.request.urlopen(request, timeout=120) as answer:
            return answer.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except urllib.error.URLError:
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("log", type=Path)
    parser.add_argument("customer")
    parser.add_argument("--intake", default="http://localhost:8000")
    parser.add_argument("--dry-run", action="store_true", help="say what would be sent")
    arguments = parser.parse_args()
    results = Counter()
    with arguments.log.open(encoding="utf-8") as lines:
        for photo in lost(lines):
            if arguments.dry_run:
                print(photo, photo.stat().st_size if photo.exists() else "gone")
                continue
            if not photo.exists():
                results["gone"] += 1
                continue
            status = send(arguments.intake, arguments.customer, photo)
            results[{201: "taken", 413: "too large", 415: "no photo", 422: "too small"}.get(status, "failed")] += 1
    for result, count in results.most_common():
        print(f"{result}: {count}")
    return 1 if results["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
