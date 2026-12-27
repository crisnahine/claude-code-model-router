"""Checks what the harbour office keyed in, before a service trips over it: python3 -m moorings.tools.check_routes staging"""
import sys

from moorings.conf import ConfigError
from moorings.services import harbour, tides
from moorings.services.runtime import configure


def problems(config):
    """One line for each thing that is wrong."""
    out = []
    for check in (harbour.routes, harbour.channels, harbour.berths):
        try:
            check(config)
        except (ConfigError, ValueError) as error:
            out.append(str(error))
    fleet = config.get_list("vessels.fleet")
    if config.get("vessels.largest") not in fleet:
        out.append(f"the largest vessel, {config.get('vessels.largest')}, isn't in the fleet")
    for vessel in fleet:
        for terminal in config.section("tides.sill"):
            try:
                least = tides.needed(vessel, terminal, config)
            except KeyError as error:
                out.append(str(error))
                continue
            if least > 0.9:
                out.append(f"{vessel} can hardly ever lie at {terminal}: it needs a tide of {least:.2f} m")
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        config = configure("tides", argv[0] if argv else "production")
    except ConfigError as error:
        print(f"check_routes: {error}", file=sys.stderr)
        return 1
    found = problems(config)
    print("\n".join(found) if found else "All is well.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
