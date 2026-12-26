"""Empties the mailbox to which customers send photos, and puts what is in it into the store."""
import imaplib
import re
import time
from email import message_from_bytes, policy
from pathlib import Path

from common import limits
from common import settings as config
from common.queue import Queue
from common.store import Store
from services.intake.checks import kind_of

PASSWORD = Path("/run/secrets/mailbox_password")
# Our mail host takes no message above this.
HOST_MAX_MB = 25
CUSTOMER = re.compile(r"photos\+(c\d+)@", re.IGNORECASE)


def largest(settings) -> int:
    """How many bytes an attachment may have."""
    return int(min(settings.get("mail.attachment_max_mb"), HOST_MAX_MB) * limits.MB)


def photos_in(raw: bytes, settings) -> tuple:
    """The customer that a mail is from, the photos in it as (name, kind, content), and the names of what we left out."""
    mail = message_from_bytes(raw, policy=policy.default)
    address = CUSTOMER.search(str(mail.get("To", "")))
    good, bad = [], []
    for part in mail.iter_attachments():
        name = part.get_filename() or "photo"
        content = part.get_payload(decode=True) or b""
        kind = kind_of(content)
        if kind in settings.get("uploads.types") and len(content) <= largest(settings):
            good.append((name, kind, content))
        else:
            bad.append(name)
    return address.group(1).lower() if address else None, good, bad


def empty(box, settings) -> int:
    """Take each unread mail. Returns how many photos came of it."""
    store, queue = Store(settings), Queue(settings, "proofs")
    count = 0
    box.select("INBOX")
    _, found = box.search(None, "UNSEEN")
    for number in found[0].split():
        _, data = box.fetch(number, "(RFC822)")
        customer, good, bad = photos_in(data[0][1], settings)
        if customer is None:
            box.copy(number, "Unknown")
            continue
        for name, kind, content in good:
            queue.put(photo=store.add(customer, name, kind, content, source="mail"), album="mail")
            count += 1
        if bad:
            Queue(settings, "mails").put(customer=customer, template="attachments_left_out", names=bad)
    return count


def main() -> None:
    settings = config.load()
    while True:
        box = imaplib.IMAP4_SSL(settings.get("mail.host"))
        box.login(settings.get("mail.user"), PASSWORD.read_text(encoding="utf-8").strip())
        print(empty(box, settings), "photos by mail", flush=True)
        box.logout()
        time.sleep(settings.get("mail.pause_seconds"))


if __name__ == "__main__":
    main()
