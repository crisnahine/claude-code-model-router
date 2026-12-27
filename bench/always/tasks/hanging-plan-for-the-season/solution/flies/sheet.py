"""The hanging plan on paper (docs/hanging-plan.md)."""
from flies.units import rounded_up


def _stay(load):
    return f"{load['show']} | {load['from']} to {load['to']} | {' + '.join(load['pieces'])}"


def _blocks(blocks):
    if blocks is None:
        return "motor"
    return " ".join(f"{count}x{size}" for size, count in blocks.items() if count) or "no blocks"


def text(plan):
    parts = [
        [f"Hanging plan, {plan['season']}"],
        [
            f"bar {load['bar']} | {load['position_cm']} cm | {_stay(load)} | {rounded_up(load['load_g'])}"
            f" | {_blocks(load['blocks'])}{' | moves' if load['moves'] else ''}"
            for load in plan["hung"]
        ],
        [f"not hung: {_stay(load)} | {load['reason']}" for load in plan["not_hung"]],
        [f"heaviest day: {plan['heaviest']['day']}, {rounded_up(plan['heaviest']['load_g'])}"],
    ]
    return "\n\n".join("\n".join(part) for part in parts if part)
