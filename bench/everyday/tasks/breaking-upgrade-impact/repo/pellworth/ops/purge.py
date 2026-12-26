"""Empties caches by hand: `python -m pellworth.ops.purge catalog "product:*"`."""
import argparse
import logging
import sys
from typing import List, Optional

from pellworth.infra.caches import BY_NAME

log = logging.getLogger("ops.purge")

# A purge of these signs people out or empties their baskets.
CAREFUL = {"sessions", "baskets"}


def purge(name: str, pattern: str, sure: bool = False) -> int:
    if name in CAREFUL and not sure:
        raise PermissionError(f"{name} needs --sure")
    if pattern.strip("*") == "" and not sure:
        raise PermissionError("the whole cache needs --sure")
    gone = BY_NAME[name].delete_pattern(pattern)
    log.warning("%d entries of %s dropped (%s)", gone, name, pattern)
    return gone


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", choices=sorted(BY_NAME))
    parser.add_argument("pattern")
    parser.add_argument("--sure", action="store_true")
    args = parser.parse_args(argv)
    try:
        print(purge(args.cache, args.pattern, args.sure))
    except PermissionError as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
