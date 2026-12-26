"""Shows what a service would run with: python3 -m moorings.tools.confshow booking --environment staging"""
import argparse
import sys

from moorings.conf import ConfigError
from moorings.services.runtime import configure


def pairs(texts):
    out = {}
    for text in texts:
        name, sign, value = text.partition("=")
        if not sign or "." not in name:
            raise argparse.ArgumentTypeError(f"write --set section.key=value, not {text!r}")
        out[name] = value
    return out


def main(argv=None, out=sys.stdout):
    parser = argparse.ArgumentParser(prog="confshow", description=__doc__.split(":")[0])
    parser.add_argument("service")
    parser.add_argument("--environment", default="production")
    parser.add_argument("--root", default="config")
    parser.add_argument("--set", action="append", default=[], metavar="SECTION.KEY=VALUE", dest="overrides")
    parser.add_argument("--only", metavar="SECTION", help="this section and those within it")
    parser.add_argument("--origins", action="store_true", help="also say where each value was set")
    args = parser.parse_args(argv)
    try:
        config = configure(args.service, args.environment, pairs(args.overrides), root=args.root)
    except argparse.ArgumentTypeError as error:
        parser.error(str(error))
    except ConfigError as error:
        print(f"confshow: {error}", file=sys.stderr)
        return 1
    for name, text, origin in config.describe():
        if args.only and not name.startswith(args.only + "."):
            continue
        shown = text.replace("\n", ", ")
        print(f"{name} = {shown}" + (f"    ({origin})" if args.origins else ""), file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
