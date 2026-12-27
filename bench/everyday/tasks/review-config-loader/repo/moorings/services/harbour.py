"""Berths, radio channels and routes: what the harbour office keys in and every other service asks for."""
from dataclasses import dataclass

VHF_CHANNELS = {*range(1, 29), *range(60, 89)} - {16, 70}  # 16 and 70 are for distress calls


@dataclass(frozen=True)
class Route:
    code: str
    start: str
    end: str
    summer_only: bool


def berths(config):
    """The numbers of the berths. Skerry counts from 101, Outer from 201."""
    first = config.get_int("harbour.first_berth")
    return range(first, first + config.get_int("harbour.berths"))


def channels(config):
    """(calling channel, working channel)"""
    found = tuple(config.get_int(f"harbour.{name}") for name in ("vhf_channel", "vhf_working"))
    for channel in found:
        if channel not in VHF_CHANNELS:
            raise ValueError(f"no VHF channel for us: {channel}")
    return found


def routes(config):
    """The open routes, in the order of the configuration, which is the order on the boards."""
    terminals = set(config.get_list("terminals.open"))
    summer = set(config.get_list("routes.summer_only", []))
    out = []
    for code in config.get_list("routes.open"):
        start, _, end = code.partition("-")
        strangers = {start, end} - terminals
        if strangers:
            raise ValueError(f"route {code} names a terminal that isn't open: {', '.join(sorted(strangers))}")
        out.append(Route(code, start, end, code in summer))
    return out


def next_free(taken, config):
    """The lowest berth that no vessel lies at, or None."""
    return next((berth for berth in berths(config) if berth not in taken), None)
