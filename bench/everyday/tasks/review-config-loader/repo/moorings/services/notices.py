"""Mail and text messages to passengers, in their language and not at night."""
import datetime
from dataclasses import dataclass

TEXTS = {
    "nb": {
        "paid": "Takk! Din plass {route} {time} er betalt. Billett {code}.",
        "late": "{route} {time} er {minutes} minutter forsinket. Billett {code} gjelder.",
        "cancelled": "{route} {time} er innstilt. Se {page} for neste avgang. Billett {code} gjelder.",
        "moved_earlier": "{route} går tidligere: {time}. Billett {code} gjelder.",
    },
    "en": {
        "paid": "Thank you! Your place on {route} at {time} is paid. Ticket {code}.",
        "late": "{route} at {time} is {minutes} minutes late. Your ticket {code} stays valid.",
        "cancelled": "{route} at {time} is cancelled. See {page} for the next one. Your ticket {code} stays valid.",
        "moved_earlier": "{route} leaves earlier: {time}. Your ticket {code} stays valid.",
    },
    "de": {
        "paid": "Danke! Ihr Platz {route} um {time} ist bezahlt. Ticket {code}.",
        "late": "{route} um {time} hat {minutes} Minuten Verspätung. Ticket {code} bleibt gültig.",
        "cancelled": "{route} um {time} fällt aus. Nächste Abfahrt: {page}. Ticket {code} bleibt gültig.",
        "moved_earlier": "{route} fährt früher: {time}. Ticket {code} bleibt gültig.",
    },
}


@dataclass(frozen=True)
class Passenger:
    code: str
    mail: str
    phone: str = ""
    language: str = ""


def language_of(passenger, config):
    """The passenger's, if we write it, or else the first of the configuration."""
    spoken = [language for language in config.get_list("notices.languages") if language in TEXTS]
    return passenger.language if passenger.language in spoken else spoken[0]


def text(kind, passenger, facts, config):
    page = config.get("notices.board_page")
    return TEXTS[language_of(passenger, config)][kind].format(code=passenger.code, page=page, **facts)


def send_at(kind, now, config):
    """When this goes out: now, or in the morning if it can wait until then."""
    if kind in config.get_list("notices.urgent"):
        return now
    start, end = config.get_int("notices.quiet_from"), config.get_int("notices.quiet_to")
    if end <= now.hour < start:
        return now
    morning = now.replace(hour=end, minute=0, second=0, microsecond=0)
    return morning if now.hour < end else morning + datetime.timedelta(days=1)


def parts(message, config):
    """A text message in pieces that a phone puts together again, cut at blanks."""
    limit = config.get_int("notices.sms_length")
    if len(message) <= limit:
        return [message]
    room = limit - len("(9/9) ")
    pieces, line = [], ""
    for word in message.split(" "):
        if line and len(line) + 1 + len(word) > room:
            pieces.append(line)
            line = ""
        line = f"{line} {word}" if line else word
    pieces.append(line)
    return [f"({number}/{len(pieces)}) {piece}" for number, piece in enumerate(pieces, 1)]


def messages(kind, passenger, facts, now, config):
    """(way, address, text, when) for each message to this passenger."""
    body, when = text(kind, passenger, facts, config), send_at(kind, now, config)
    out = [("mail", passenger.mail, body, when)]
    if passenger.phone and config.get_bool("notices.sms.enabled"):
        out += [("sms", passenger.phone, part, when) for part in parts(body, config)]
    return out
