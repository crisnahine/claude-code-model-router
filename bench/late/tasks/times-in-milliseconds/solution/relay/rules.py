"""Rules that customers write for their parcels, in rules.json: `{"when": "age > 3600 and tries >= 2", "then": "call", "after": 90}`.
Their handbook has `age` and `after` in seconds, with fractions if they like."""
import ast
import operator

from . import clock

OPS = {ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Eq: operator.eq}


def _value(node, names):
    if isinstance(node, ast.BoolOp):
        values = [_value(v, names) for v in node.values]
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        return OPS[type(node.ops[0])](_value(node.left, names), _value(node.comparators[0], names))
    if isinstance(node, ast.Name):
        return names[node.id]
    if isinstance(node, ast.Constant):
        return node.value
    raise ValueError("not a rule")


def decide(rules, seen, tries):
    """The first rule that holds for a parcel last seen at `seen`: `(what to do, when)`, or None."""
    now = clock.now()
    for rule in rules:
        if _value(ast.parse(rule["when"], mode="eval").body, {"age": (now - seen) / 1000, "tries": tries}):
            return rule["then"], now + clock.from_seconds(rule.get("after", 0))
    return None
