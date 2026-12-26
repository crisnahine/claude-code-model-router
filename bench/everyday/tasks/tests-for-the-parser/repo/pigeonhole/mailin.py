"""Turns a mail into a case, or adds it to one (docs/mail-in.md)."""
import datetime
import email
import email.policy
import email.utils
import html
import re

from pigeonhole import routing
from pigeonhole.case import Case, Message, bare_subject

MOST_CHARACTERS = 200_000
REOPEN_DAYS = 30
OWN_DOMAIN = "wrenfield.example"
NUMBER = re.compile(r"\[(WH-[0-9]+)\]", re.IGNORECASE)
QUOTE_STARTS = [re.compile(pattern, re.IGNORECASE) for pattern in (
    r"on .{6,200} wrote:\s*$", r"am .{6,200} schrieb .{1,100}:\s*$", r"le .{6,200} a écrit\s*:\s*$",
    r"-{2,}\s*(original message|forwarded message|ursprüngliche nachricht)\s*-{2,}\s*$", r"(from|von|de)\s?:\s.*@.*$")]


def own_words(text):
    """The part of a mail that its sender typed: no quoted mail, no signature."""
    kept = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if line == "-- " or any(start.match(line.strip()) for start in QUOTE_STARTS):
            break
        if not line.startswith(">"):
            kept.append(line.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()[:MOST_CHARACTERS]


def _from_html(source):
    source = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", source)
    source = re.sub(r"(?i)<(br|/p|/div|/li|/tr)\b[^>]*>", "\n", source)
    return html.unescape(re.sub(r"<[^>]+>", "", source))


def _text_of(mail):
    body = mail.get_body(preferencelist=("plain", "html"))
    if body is None:
        return ""
    text = body.get_content()
    text = own_words(_from_html(text) if body.get_content_type() == "text/html" else text)
    names = [part.get_filename() for part in mail.iter_attachments() if part.get_filename()]
    return text + (f"\n\nWith the mail: {', '.join(names)}" if names else "")


def skipped(mail):
    """Why a mail is passed over, or None when it isn't."""
    if (mail["Auto-Submitted"] or "no").split(";")[0].strip().lower() != "no":
        return "an automatic answer"
    if email.utils.parseaddr(str(mail["From"] or ""))[1].lower().endswith("@" + OWN_DOMAIN):
        return "a mail of our own"
    return None


def take(store, raw, now, rules):
    """Put a mail, given as bytes, into the store. Returns the case, or None if it was passed over."""
    mail = email.message_from_bytes(raw, policy=email.policy.default)
    if skipped(mail):
        return None
    subject, text = str(mail["Subject"] or ""), _text_of(mail)
    name, address = email.utils.parseaddr(str(mail["From"] or ""))
    message = Message(now, "mail", name or address, text)
    named = NUMBER.search(subject)
    case = store.get(named.group(1)) if named else None
    if case is not None:
        closed = case.closed_on()
        if closed is None or now - closed <= datetime.timedelta(days=REOPEN_DAYS):
            case.messages.append(message)
            case.status = "open"
            return case
    mailbox = email.utils.parseaddr(str(mail["To"] or ""))[1].lower()
    new = Case("", bare_subject(subject), name, address.lower(), mailbox, now, messages=[message])
    if case is not None:
        new.messages.append(Message(now, "note", "pigeonhole", f"Follows {case.number}, closed on {closed:%Y-%m-%d}."))
    new.team, new.tags = routing.route(rules, mailbox, f"{new.subject}\n{text}")
    return store.add(new)
