import argparse
import sys

from snowplant import plan as plans
from snowplant import simulate
from snowplant.errors import PlanError


def clock(plan, seconds):
    whole = (plan.starts * 60 + int(seconds)) % 86400
    return f"{whole // 3600:02}:{whole // 60 % 60:02}:{whole % 60:02}"


def report(plan):
    outcomes, valves, meter = simulate.play(plan)
    lines = []
    for name in sorted(plan.guns):
        snow = ", ".join(f"{clock(plan, begin)}-{clock(plan, end)}" for begin, end in valves[name].snow) or "no snow"
        ended = ", ".join(outcome for outcome, run in zip(outcomes, plan.runs) if run.gun == name) or "no run"
        lines.append(f"{name}  {snow}  ({ended})")
    lines.append(f"most at once: {meter.most_water} of {plan.house['water']} l/s, {meter.most_air} of {plan.house['air']} m3/min")
    return "\n".join(lines)


def main(argv=None):
    top = argparse.ArgumentParser(prog="snowplant", description="The snow guns of Grauwacht.")
    commands = top.add_subparsers(dest="command", required=True)
    for name, text in (("check", "look for mistakes in a plan"), ("simulate", "play the night of a plan")):
        commands.add_parser(name, help=text).add_argument("plan")
    args = top.parse_args(argv)
    try:
        plan = plans.load(args.plan)
    except (PlanError, OSError) as error:
        print(f"snowplant: {error}", file=sys.stderr)
        return 1
    print(f"{len(plan.runs)} runs, no mistakes" if args.command == "check" else report(plan))
    return 0
