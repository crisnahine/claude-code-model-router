#!/usr/bin/env python3
"""Writes the docs' diagrams and badges, the docs' page heads and index, and the site's generated parts.

Run: python3 tools/docs_assets.py            write everything
     python3 tools/docs_assets.py --check    fail if anything on disk differs
"""
from __future__ import annotations

import dataclasses
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docs_pages import PAGES, attr, rel, with_head  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/crisnahine/claude-code-model-router"

SANS = '-apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans", Helvetica, Arial, sans-serif'
MONO = 'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace'
ARROW = 'class="lnm" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"'

# The five rung colors run from the cheapest level (lookup) to the strongest (frontier).
LIGHT = {
    "card": "#FFFFFF", "line": "#D2DBE7", "ink": "#0C1524", "muted": "#4A5871",
    "faint": "#E7EDF5", "route": "#A65200", "routesoft": "#FFF1DE",
    "rungs": ["#0E8C6F", "#0A78B8", "#3B57D6", "#6D3FD1", "#A72C8A"],
}
DARK = {
    "card": "#0F1828", "line": "#26344B", "ink": "#E7EDF6", "muted": "#9BA9BD",
    "faint": "#1A263A", "route": "#FFB23E", "routesoft": "#33260F",
    "rungs": ["#38D3A8", "#45B4F2", "#8196FF", "#AA8BFF", "#F27BCD"],
}


def esc(s: str) -> str:
    return html.escape(str(s), quote=False)


def width_of(text: str, size: float, mono: bool = False, bold: bool = False) -> float:
    """A safe upper bound on rendered width: per-character widths at or above the widest font in the stacks
    (bold "standard" is 3.9em in SF Pro, 4.1em in Segoe UI and 4.2em in Arial; this gives it 4.6em)."""
    return len(text) * size * (0.61 if mono else (0.58 if bold else 0.54))


def palette_css(p: dict) -> str:
    rules = [
        f".card{{fill:{p['card']};stroke:{p['line']}}}", f".ink{{fill:{p['ink']}}}",
        f".mut{{fill:{p['muted']}}}", f".faint{{fill:{p['faint']}}}", f".ln{{stroke:{p['line']}}}",
        f".lnm{{stroke:{p['muted']}}}", f".rt{{fill:{p['route']}}}",
        f".rts{{stroke:{p['route']}}}", f".rtsoft{{fill:{p['routesoft']}}}", f".halo{{stroke:{p['card']}}}",
    ]
    for i, c in enumerate(p["rungs"], 1):
        rules.append(f".r{i}{{fill:{c}}}.r{i}s{{stroke:{c}}}")
    return "".join(rules)


def style() -> str:
    return (f"<style>text{{font-family:{SANS}}}.mono{{font-family:{MONO}}}.b{{font-weight:600}}"
            + palette_css(LIGHT) + "@media (prefers-color-scheme: dark){" + palette_css(DARK) + "}</style>")


def svg(w: int, h: int, title: str, label: str, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{attr(label)}">\n<title>{esc(title)}</title>\n'
            f"{style()}\n{body}\n</svg>\n")


def text(x, y, s, cls="ink", size=13, anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:g}" y="{y:g}" class="{cls}" font-size="{size}"{a}>{esc(s)}</text>'


def lines(x, y, rows, cls="mut", size=13, step=None):
    step = step or round(size * 1.5)
    return "".join(text(x, y + i * step, row, cls, size) for i, row in enumerate(rows))


def card(x, y, w, h, rx=12, cls="card", sw=1):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx}" class="{cls}" stroke-width="{sw}"/>'


def pill(x, y, label, size):
    w = width_of(label, size, True) + 20
    return (f'<rect x="{x:g}" y="{y:g}" width="{w:.0f}" height="24" rx="12" class="faint"/>'
            + text(x + w / 2, y + 12 + size * 0.36, label, "mono ink", size, "middle"))


def frame(w, h):
    return f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16" class="card"/>'


# Cards on the index for pages that carry no page head of their own.
EXTRA_CARDS = [("README.md", "Model Router", "What does it do, and how do I install it?", 1)]
GROUPS = {1: ("Start here", "What it is, and the questions people ask first."),
          2: ("How it works", "How it is built, its words, whom it trusts, and what it costs to run."),
          3: ("Evidence", "What it follows, and what was measured and tested."),
          4: ("The project", "What changed, and how to take part.")}
CARDS_START, CARDS_END = "<!-- Cards, written by tools/docs_assets.py from PAGES in tools/docs_pages.py. -->", "<!-- End of cards. -->"


def cards() -> str:
    out = [CARDS_START, "<table>"]
    for group, (name, blurb) in GROUPS.items():
        shown = [p for p in EXTRA_CARDS + PAGES if p[3] == group and p[0] != "docs/README.md"]
        out.append(f'<tr><th colspan="2" align="left">{name}<br><sub>{blurb}</sub></th></tr>')
        for k in range(0, len(shown), 2):
            out.append("<tr>")
            for path, title, question, _ in shown[k:k + 2]:
                out.append(f'<td width="50%" valign="top"><a href="{rel("docs/README.md", path)}"><b>{title}</b></a>'
                           f'<br>{question}</td>')
            if len(shown[k:k + 2]) == 1:
                out.append('<td width="50%"></td>')
            out.append("</tr>")
    out += ["</table>", CARDS_END]
    return "\n".join(out)


BADGES = [
    ("version", "version", None),
    ("claude-code", "claude code", None),
    ("node", "node.js", "only where mods are blocked"),
    ("license", "license", "Apache-2.0"),
]


def badge(label: str, value: str) -> str:
    size, h = 12, 28
    lw = 34 + width_of(label, size, True)
    vw = 22 + width_of(value, size, True)
    w = round(lw + vw)
    rungs = "".join(f'<path d="M11 {9 + 5 * k}H19" class="r{3 - k}s" stroke-width="2.4" stroke-linecap="round"/>'
                    for k in range(3))
    body = (f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{h / 2 - 0.5}" class="card" stroke-width="1"/>'
            f'<path d="M{lw:.1f} 1V{h - 1}" class="ln" stroke-width="1"/>'
            f'<rect x="{lw + 0.5:.1f}" y="1" width="{vw - 1.5:.1f}" height="{h - 2}" rx="{h / 2 - 1}" class="faint"/>'
            f'<rect x="{lw + 0.5:.1f}" y="1" width="14" height="{h - 2}" class="faint"/>'
            + rungs
            + text(27, 18.5, label, "mono mut", size)
            + text(lw + vw / 2, 18.5, value, "mono ink b", size, "middle"))
    return svg(w, h, f"{label}: {value}", f"{label}: {value}", body)


def badge_assets(version: str, floor: str) -> dict:
    filled = {"version": version, "claude-code": f"{floor} or later"}
    return {f"badge-{slug}.svg": badge(label, value or filled[slug]) for slug, label, value in BADGES}


WORKS = [  # the work as the guide in hooks/core/guide.ts has it, the model Claude names for it, what it is called here, and examples
    ("to find one thing, read out what plainly stands in a few files or pages, or run checks and report what they print", "haiku", "Haiku",
     "Where a setting is read, the total on an invoice, a test run and what failed"),
    ("to find or list every one of something, apply written rules to records or settings, sort by given criteria, answer what given files settle, check a worked-out answer, figure or quote against the files it came from, or write, move or fix something to a brief that settles the approach (for a fix, the cause too), where tests or a comparison would show a fault", "sonnet", "Sonnet",
     "Claims by a policy, every use of a setting, a function to its spec"),
    ("design or review and each part of one (a search for defects too, however mechanical, and whether a finding is real), open research, a cause nobody has found (even behind a failing test), a test suite that must catch faults nobody has seen yet, security or concurrency work, and any judgment that no written rule or brief settles", None, "Your own model",
     "A security review, a bug nobody can reproduce, tests for faults not seen yet"),
]


def check_works_against_guide(guide: str):
    """The picture gives each kind of work in the words Claude reads."""
    gone = [work for work, model, *_ in WORKS if work not in guide or (model and f"['{model}', '{work}', " not in guide)]
    if gone:
        raise SystemExit(f"WORKS differs from hooks/core/guide.ts: {gone}")


def diagram_works() -> str:
    w, h = 920, 432
    out = [frame(w, h), text(32, 42, "Which model an agent runs on", "ink b", 17),
           text(32, 66, "Claude chooses by the work, from a short guide under its list of agents.", "mut", 13.5)]
    rows = [(["Find one thing, read out what plainly stands there,", "or run checks and report what they print"], "r1", "names haiku"),
            (["List every one, apply written rules, answer from files,", "or write to a brief that settles the approach"], "r2", "names sonnet"),
            (["Everything else: design, review, open research, security,", "concurrency, and judgment that no rule or brief settles"], "r4", "names none")]
    for k, ((heading, rung, call), (*_, model, examples)) in enumerate(zip(rows, WORKS)):
        y = 92 + k * 92
        out.append(card(32, y, 540, 80, rx=12))
        out.append(f'<rect x="33" y="{y + 14}" width="4" height="52" rx="2" class="{rung}"/>')
        out.append(lines(52, y + 25, heading, "ink b", 13.5, 18))
        out.append(text(52, y + 65, examples, "mut", 11.5))
        out.append(f'<path d="M580 {y + 40}H640M635 {y + 35}L640 {y + 40}L635 {y + 45}" {ARROW}/>')
        out.append(card(652, y, 236, 80, rx=12))
        out.append(f'<circle cx="676" cy="{y + 30}" r="6" class="{rung}"/>' + text(692, y + 35, model, "ink b", 15))
        out.append(text(676, y + 61, f"the call {call}", "mut", 12.5))
    out.append(lines(32, 392, ["In a Fable session, the call names opus for the last row too, save for hours of work by one agent alone.",
                               "Your limits, your own words, your rule for an agent and a stronger model in the agent's file come before Claude's choice."],
                     "mut", 13, 20))
    title = "Which model an agent runs on, by its work"
    label = ("Claude names Haiku to find one thing, read out what plainly stands in a few files or pages, or run checks and report what they print, "
             "and Sonnet to find or list every one of something, apply written rules to records or settings, sort by given criteria, answer what given files settle, check a worked-out answer, figure or quote against the files it came from, or write, move or fix something to a brief that settles the approach (for a fix, the cause too), where tests or a comparison would show a fault. "
             "For everything else, such as design, review and research, it names no model, so the agent runs on the session's own. In a Fable "
             "session it names Opus for that too, save for hours of work by one agent alone. Your limits, your own words, your rule for an "
             "agent, and a stronger model in the agent's own file come before Claude's choice.")
    return svg(w, h, title, label, "".join(out))


def diagram_redo() -> str:
    w, h = 920, 336
    out = [frame(w, h), text(32, 42, "Redo escalation", "ink b", 17),
           text(32, 66, "A call Claude marks as a redo climbs from the run it redoes. Here, in an Opus session.", "mut", 13.5)]
    steps = [
        ("1. Agent call", ["Runs on the model", "that fits the work:"], "sonnet, medium", 2),
        ("2. Claude marks it", ["The result fell short:", '"Redo:" goes in front'], None, -1),
        ("3. Your own model", ["The redo runs on your", "session's own model:"], "opus, medium", 4),
        ("4. Then the effort", ["Short again: the same", "model, one step up:"], "opus, high", 4),
    ]
    cw, gap, top = 196, 28, 92
    for k, (head, body, code, accent) in enumerate(steps):
        x = 32 + k * (cw + gap)
        out.append(card(x, top, cw, 104, rx=12))
        stripe = "rt" if accent == -1 else f"r{accent}"
        out.append(f'<rect x="{x + 1}" y="{top + 14}" width="4" height="76" rx="2" class="{stripe}"/>')
        out.append(text(x + 18, top + 30, head, "ink b", 14.5))
        out.append(lines(x + 18, top + 54, body, "mut", 13, 19))
        if code:
            out.append(text(x + 18, top + 54 + 19 * len(body), code, "mono ink", 12))
        if k < 3:
            ax = x + cw
            out.append(f'<path d="M{ax + 6} {top + 52}H{ax + gap - 6}M{ax + gap - 11} {top + 47}L{ax + gap - 6} '
                       f'{top + 52}L{ax + gap - 11} {top + 57}" {ARROW}/>')
    track = top + 126
    out.append(f'<path d="M{32 + cw / 2} {track}H{32 + 3 * (cw + gap) + cw / 2}" class="ln" stroke-width="3" '
               'stroke-linecap="round"/>')
    for k in range(4):
        out.append(f'<circle cx="{32 + k * (cw + gap) + cw / 2}" cy="{track}" r="5" class="faint"/>')
    last = 32 + 3 * (cw + gap) + cw / 2
    out.append(f'<circle cx="{last}" cy="{track}" r="11" class="halo" fill="none" stroke-width="5"/>'
               f'<circle cx="{last}" cy="{track}" r="9" class="rt"/>')
    note = ["From xhigh on Opus, a redo goes to the next stronger model where a max_tier you set allows one, else one more effort step.",
            "Not a redo: the same call sent again unmarked. Runs as named: a redo that names a stronger model than the run it redoes.",
            "Never redone: a workflow stage. A background agent's run counts once the agent stops with an answer."]
    out.append(lines(32, 264, note, "mut", 13, 20))
    title = "Redo escalation: your own model, then more effort"
    label = ("A call runs on the model that fits its work, for example Sonnet at medium effort. When its result falls short, Claude marks a redo by "
             "starting the call's description with Redo. The redo runs on the session's own model, here Opus at medium. When that falls short "
             "too, the next redo runs the same model one effort step up, Opus at high. From xhigh on Opus, a redo goes to the next stronger model "
             "where a max_tier you set allows one, else one more effort step.")
    return svg(w, h, title, label, "".join(out))


def chip_row(x, y, labels, size=12, gap=8):
    out, cx = [], x
    for label in labels:
        w = width_of(label, size, True) + 16
        out.append(f'<rect x="{cx:g}" y="{y:g}" width="{w:.0f}" height="26" rx="6" class="card" stroke-width="1"/>'
                   + text(cx + 9, y + 13 + size * 0.36, label, "mono ink", size))
        cx += w + gap
    return "".join(out)


def diagram_two_paths() -> str:
    w, h = 920, 540
    out = [frame(w, h), text(32, 42, "Two paths, one router", "ink b", 17),
           text(32, 66, "The mod and the settings hooks run the same TypeScript, so both decide a call the same way.", "mut", 13.5)]
    out.append(card(32, 92, 410, 100, rx=12, cls="faint", sw=0))
    out.append(text(52, 118, "Claude Code engine events", "ink b", 14.5))
    out.append(chip_row(52, 128, ["prompt.attachment", "agent.spawn", "tool.call"], 11.5, 6))
    out.append(chip_row(52, 158, ["turn.step", "turn.complete"], 11.5, 6))
    out.append(card(32, 222, 410, 126, rx=12))
    out.append('<rect x="33" y="238" width="4" height="94" rx="2" class="r2"/>')
    out.append(text(52, 252, "The mod: hooks/router.ts", "ink b", 15))
    out.append(lines(52, 276, ["Primary path. Gives Claude the guide, holds each spawn",
                               "to your rules and each request to your limits. Chooses",
                               "your conversation's model with session_routing. Answers",
                               "/model-router. With a person: status line and pane."], "mut", 13, 19))
    out.append(card(478, 92, 410, 256, rx=12, cls="faint", sw=0))
    out.append(text(498, 120, "Settings hooks: hooks/hooks.json", "ink b", 14.5))
    out.append(chip_row(498, 130, ["SessionStart", "UserPromptSubmit", "PreToolUse"], 11.5))
    out.append(chip_row(498, 160, ["UserPromptExpansion", "PostToolUse"], 11.5))
    out.append(chip_row(498, 190, ["PostToolUseFailure", "SubagentStart"], 11.5))
    out.append(chip_row(498, 220, ["SubagentStop", "PostModelSwitch", "Stop"], 11.5))
    out.append(card(498, 256, 370, 72, rx=10))
    out.append('<rect x="499" y="268" width="4" height="48" rx="2" class="r4"/>')
    out.append(lines(516, 278, ["Fallback, where mods are blocked: Node.js runs the",
                                "router from each hook. If it can't, guard.sh holds",
                                "your limits. Beside the mod nearly all end at once."], "mut", 12.5, 18))
    out.append(f'<path d="M237 192V216M232 211L237 216L242 211" {ARROW}/>')
    out.append(f'<path d="M237 348V374H410V398M405 393L410 398L415 393" {ARROW}/>')
    out.append(f'<path d="M683 348V374H510V398M505 393L510 398L515 393" {ARROW}/>')
    out.append(text(250, 367, "hooks/mod", "mono mut", 11.5))
    out.append(text(696, 367, "scripts/hook.sh, classic", "mono mut", 11.5))
    out.append(card(132, 404, 656, 110, rx=12))
    out.append('<rect x="133" y="420" width="4" height="78" rx="2" class="rt"/>')
    out.append(text(156, 434, "hooks/core: one router, in TypeScript", "ink b", 15))
    out.append(chip_row(156, 450, ["world", "registry", "limits", "pick", "route", "notes", "book"], 11.5))
    out.append(text(156, 500, "One decision, one set of texts for both paths. scripts/router.mjs bundles it with classic/ for Node.js.", "mut", 13))
    title = "Two control paths, one router"
    label = ("Claude Code engine events, such as prompt.attachment, agent.spawn, tool.call, turn.step and turn.complete, reach the mod, "
             "hooks/router.ts. It gives Claude the guide, holds each spawn to your rules and each request to your limits, chooses your conversation's model where session_routing is on, and answers "
             "/model-router, also in claude -p. With a person at the prompt it shows the status line and the pane. Settings hooks in hooks/hooks.json (SessionStart, UserPromptSubmit, "
             "UserPromptExpansion, PreToolUse, PostToolUse, PostToolUseFailure, SubagentStart, SubagentStop, PostModelSwitch, Stop) are the "
             "fallback where mods are blocked. scripts/hook.sh runs the same router with Node.js, through classic, or, where Node.js is missing or fails, "
             "scripts/guard.sh, which holds only max_tier and min_tier. Beside the mod they end at once, but for one that notes that a session started and, under max_tier, one that tells of a hook of type agent on a stronger model. Both paths run "
             "hooks/core, one router.")
    return svg(w, h, title, label, "".join(out))


PRECEDENCE = [
    ("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", "runs every agent on one model; one outside your limits is refused", True),
    ("Your own words", 'a prompt such as "use opus for this", for a call that names that model', False),
    ("Your rule for the agent", "in ~/.claude/model-router.json; a project's can only raise a call", False),
    ("The call's model or the agent file's", "when both name one, the stronger of the two", False),
    ("CLAUDE_CODE_SUBAGENT_MODEL", "where neither names one, except for Explore, Plan and 3 more built-ins", True),
    ("Your session's own model", "or the model of the agent that started it; for the built-in Explore, Haiku", False),
]


def diagram_precedence() -> str:
    w, h = 920, 520
    out = [frame(w, h), text(32, 42, "Who decides the model", "ink b", 17),
           text(32, 66, "Strongest first: the first source that names a model wins. A redo without a stronger model named climbs past 3 to 6.",
                "mut", 13.5)]
    top, rh = 92, 60
    for k, (head, detail, is_env) in enumerate(PRECEDENCE):
        y = top + k * rh
        out.append(card(32, y, 560, 52, rx=10))
        if k == 3:
            out.append(f'<rect x="32.5" y="{y + 0.5}" width="559" height="51" rx="10" class="rtsoft"/>')
        out.append(f'<circle cx="62" cy="{y + 26}" r="14" class="faint"/>')
        out.append(text(62, y + 31, str(k + 1), "ink b", 14, "middle"))
        out.append(text(88, y + 22, head, ("mono ink b" if is_env else "ink b"), 13 if is_env else 14))
        out.append(text(88, y + 41, detail, "mut", 12.5))
    out.append(f'<rect x="22" y="{top + 3 * rh + 8}" width="5" height="36" rx="2.5" class="rt"/>')
    out.append(f'<path d="M592 {top + 3 * rh + 26}H612V{top + 26}H624M619 {top + 21}L624 {top + 26}L619 {top + 31}" '
               f'{ARROW}/>')
    cap = ["For 2 to 6, the winner must be", "usable: inside your limits, open", "in your model lists, not resting", "after failures. If not, the next", "usable one up runs, as far as your",
           "session's own model or min_tier,", "else the strongest one under it."]
    out.append(card(632, 92, 256, 66 + 19 * len(cap), rx=12))
    out.append(f'<rect x="633" y="108" width="4" height="{34 + 19 * len(cap)}" rx="2" class="rt"/>')
    out.append(text(652, 120, "Then your limits", "ink b", 14.5))
    out.append(lines(652, 146, cap, "mut", 12.5, 19))
    ey = 92 + 66 + 19 * len(cap) + 16
    out.append(card(632, ey, 256, 143, rx=12))
    out.append(f'<rect x="633" y="{ey + 16}" width="4" height="111" rx="2" class="r3"/>')
    out.append(text(652, ey + 28, "And the effort", "ink b", 14.5))
    out.append(lines(652, ey + 54, ["Claude Code's own. A subagent's", "is at most high where nobody", "chose one. The router sets one", "only on a redo and by what", "model-router.json says."], "mut", 13, 19))
    out.append(text(32, 476, "CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL, when it is set, decides the model of every workflow agent.", "mut", 13))
    out.append(text(32, 496, "The call's model is the one Claude names by the work, from the guide under the list of agents.", "mut", 13))
    title = "Who decides the model: the order of authority"
    label = ("Strongest first: CLAUDE_CODE_SUBAGENT_MODEL_FORCE, then your own words for a call that names the model you asked for, then your rule for "
             "the agent in model-router.json, then the model the call or the agent's file names, the stronger one when both do, then "
             "CLAUDE_CODE_SUBAGENT_MODEL, which leaves out the built-in Explore, Plan, web-fetch, claude-code-guide and statusline-setup, then the session's own model or that of the agent that started this one, or Haiku for Explore. An agent "
             "that CLAUDE_CODE_SUBAGENT_MODEL_FORCE puts on a model outside max_tier and min_tier is refused, unless your organization's managed "
             "settings set it. Any other winner must be inside max_tier, no weaker than min_tier, allowed by your settings and not resting after failed calls, else the "
             "next usable model up runs, as far as your session's own or min_tier, or the strongest one under it. A project's rule can only raise a call. A redo "
             "that names no stronger model climbs past the last four. CLAUDE_CODE_WORKFLOW_SUBAGENT_MODEL, when it is set, decides the model of every "
             "workflow agent. The effort is Claude Code's own, and for a subagent at most high where nobody chose one. The router sets one only on a redo and by what model-router.json says.")
    return svg(w, h, title, label, "".join(out))


def diagram_stop_checks() -> str:
    w, h = 920, 486
    out = [frame(w, h), text(32, 42, "The check before a turn ends", "ink b", 17),
           text(32, 66, "The Stop hook runs one check. It asks once, then lets the turn end.", "mut", 13.5)]
    out.append(card(320, 88, 280, 50, rx=25))
    out.append(text(460, 118, "Claude is about to end the turn", "ink b", 13.5, "middle"))
    out.append(f'<path d="M460 138V176M455 171L460 176L465 171" {ARROW}/>')
    x, name = 255, "verify_gate"
    when = ["an agent (a subagent or workflow stage) changed", "code, and no check ran after that edit."]
    then = ["Claude is asked once before the turn ends to run", "the project's own check. Where none covers it, a",
            "risky change goes to model-router:reviewer.", "Off in /config."]
    out.append(card(x, 182, 410, 252, rx=12))
    out.append(text(x + 20, 212, name, "mono ink b", 14))
    out.append(pill(x + 26 + width_of(name, 14, True), 194, "on by default", size=11.5))
    out.append(text(x + 20, 244, "Asks when", "mut b", 12))
    out.append(lines(x + 20, 266, when, "ink", 13, 20))
    out.append(f'<path d="M{x + 20} 306H{x + 390}" class="ln" stroke-width="1"/>')
    out.append(text(x + 20, 330, "Then", "mut b", 12))
    out.append(lines(x + 62, 330, then, "ink", 13, 19))
    out.append(text(x + 20, 412, "Else", "mut b", 12))
    out.append(text(x + 62, 412, "The turn ends.", "ink", 13))
    out.append(card(32, 182, 200, 120, rx=12))
    out.append(text(52, 212, "Documents, data, and", "ink b", 13))
    out.append(text(52, 232, "Claude's own edits", "ink b", 13))
    out.append(lines(52, 258, ["bring no ask. The turn", "ends as usual."], "ink", 13, 20))
    out.append(text(32, 464, "A subagent, workflow or teammate still at work holds the check back, since the turn "
                    "isn't done. A shell or monitor doesn't.", "mut", 13))
    title = "The check before a turn ends: verify_gate"
    label = ("When Claude is about to end a turn, the Stop hook runs one check. verify_gate, on by default, asks "
             "once for the project's own check when an agent changed code and no check ran after it. Where none "
             "covers it, a risky change goes to model-router:reviewer. Documents and edits by the main "
             "conversation bring no ask.")
    return svg(w, h, title, label, "".join(out))


@dataclasses.dataclass(frozen=True)
class Snapshot:
    """Everything `build` reads, taken once: the plugin's version, its release date and its Claude Code floor, the
    guide Claude reads for choosing a model, and the text of every page it rewrites."""
    version: str
    released: str
    claude_code: str
    guide: str
    texts: dict


# The pages that state the current floor; the changelog keeps the floor of its day.
FLOOR_PAGES = ("README.md", "CONTRIBUTING.md", "plugins/model-router/README.md", "docs/FAQ.md", "docs/GUIDE.md", "site/llms.txt", "site/index.html")
FLOOR = re.compile(r"Claude Code \d+(?:\.\d+)+ or later")


def with_floor(text: str, floor: str) -> str:
    return FLOOR.sub(f"Claude Code {floor} or later", text)


FAQ_HTML = ("<!-- FAQ, written by tools/docs_assets.py from docs/FAQ.md. -->", "<!-- End of FAQ. -->")


def faq_entries(text: str) -> list:
    blocks, fenced = [], False
    for line in text.split("\n"):
        if line.startswith("```"):
            fenced = not fenced
        if line.startswith("## ") and not fenced:
            blocks.append([line[3:]])
        elif blocks:
            blocks[-1].append(line)
    # The marks of tools/headline.py around a figure stay in the page.
    return [(lines[0].strip(), " ".join(re.sub(r"<!--.*?-->", "", "\n".join(lines[1:])).split())) for lines in blocks]


def md_link(target: str) -> str:
    if target.startswith("http"):
        return target
    path, _, anchor = target.partition("#")
    resolved = (ROOT / "docs" / path).resolve().relative_to(ROOT).as_posix()
    return f"{REPO}/blob/main/{resolved}" + (f"#{anchor}" if anchor else "")


def md_html(s: str) -> str:
    s = esc(s)
    s = re.sub(r"`([^`]+)`|\*\*([^*`]+)\*\*", lambda m: f"<code>{m.group(1)}</code>" if m.group(1) else f"<strong>{m.group(2)}</strong>", s)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: f'<a href="{attr(md_link(html.unescape(m.group(2))))}">{m.group(1)}</a>', s)


def site_faq_html(faq: str) -> str:
    items = [f'<details{" open" if i == 0 else ""}><summary><h3>{esc(q)}</h3></summary><p>{md_html(a)}</p></details>'
             for i, (q, a) in enumerate(entry for entry in faq_entries(faq) if entry[0] not in ("Why not just use Sonnet?", "What does it cost?"))]  # the site has a section on each of the two
    return FAQ_HTML[0] + "\n" + "\n".join(items) + "\n" + FAQ_HTML[1]


def between(current: str, marks: tuple, body: str, where: str) -> str:
    before, start, rest = current.partition(marks[0])
    end, after = rest.partition(marks[1])[1:]
    if not (start and end):
        raise SystemExit(f"{where}: no {(marks[1] if start else marks[0])!r} marker")
    return before + body + after


def site_page(page: str, faq: str, snap: Snapshot, diagrams: dict) -> str:
    page = badge_alt(between(page, FAQ_HTML, site_faq_html(faq), "site/index.html"), snap.version)
    for pattern, value in ((r'"softwareVersion": "[^"]*"', f'"softwareVersion": "{snap.version}"'),
                           (r'Version [^,]+, released <time datetime="[^"]*">[^<]*</time>',
                            f'Version {snap.version}, released <time datetime="{snap.released}">{snap.released}</time>')):
        page, found = re.subn(pattern, lambda m: value, page)
        if found != 1:
            raise SystemExit(f"site/index.html: expected one match for {pattern}, found {found}")
    for name, body in diagrams.items():  # the alt text of each diagram the site shows is its SVG's aria-label
        alt = re.search(r'aria-label="([^"]*)"', body)[1].replace("&#x27;", "'")
        page = re.sub(rf'(<img src="assets/{re.escape(name)}"[^>]*? alt=")[^"]*"', lambda m: m.group(1) + alt + '"', page)
    return page


def badge_alt(page: str, v: str) -> str:
    return re.sub(r'(badge-version\.svg"[^>]*? alt=")version [^"]*"', rf'\g<1>version {v}"', page)


def release_date(v: str) -> str:
    m = re.search(rf"^## {re.escape(v)} - (\d{{4}}-\d{{2}}-\d{{2}})$", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
                  re.M)
    if not m:
        raise SystemExit(f"CHANGELOG.md has no '## {v} - <date>' section")
    return m.group(1)


def contrast(a: str, b: str) -> float:
    def lum(hexcolor):
        c = [int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def palette_problems() -> list:
    found = []
    for name, p in (("light", LIGHT), ("dark", DARK)):
        for surface in ("card", "faint"):
            for token, need in (("ink", 7), ("muted", 4.5), ("route", 4.5)):
                if contrast(p[token], p[surface]) < need:
                    found.append(f"{name}: {token} on {surface} is {contrast(p[token], p[surface]):.2f}:1, under {need}")
            for i, c in enumerate(p["rungs"], 1):
                if surface != "faint" and contrast(c, p[surface]) < 3:
                    found.append(f"{name}: rung {i} on {surface} is {contrast(c, p[surface]):.2f}:1, under 3")
    return found


def snapshot() -> Snapshot:
    manifest = json.loads((ROOT / "plugins/model-router/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
    return Snapshot(
        version=manifest["version"], released=release_date(manifest["version"]), claude_code=manifest["engines"]["claude-code"].removeprefix(">="),
        guide=(ROOT / "plugins/model-router/hooks/core/guide.ts").read_text(encoding="utf-8"),
        texts={path: (ROOT / path).read_text(encoding="utf-8") for path in {*(page[0] for page in PAGES), *FLOOR_PAGES}})


def build(snap: Snapshot) -> dict:
    """The files to write, by path, for a snapshot of the inputs, reading no file."""
    check_works_against_guide(snap.guide)
    diagrams = {"works.svg": diagram_works(), "redo-escalation.svg": diagram_redo(), "two-paths.svg": diagram_two_paths(),
                "precedence.svg": diagram_precedence(), "stop-checks.svg": diagram_stop_checks()}
    files = {f"docs/assets/{name}": body for name, body in {**badge_assets(snap.version, snap.claude_code), **diagrams}.items()}
    pages = {**snap.texts, **{path: with_head(path, snap.texts[path]) for path, *_ in PAGES}}
    pages["docs/README.md"] = between(pages["docs/README.md"], (CARDS_START, CARDS_END), cards(), "docs/README.md")
    pages["README.md"] = badge_alt(pages["README.md"], snap.version)
    pages["site/index.html"] = site_page(pages["site/index.html"], pages["docs/FAQ.md"], snap, diagrams)
    return {**files, **pages, **{path: with_floor(pages[path], snap.claude_code) for path in FLOOR_PAGES}}


def sync(files: dict, check: bool, root: Path = ROOT) -> list:
    """Write `files` under `root`, or with `check` report each one that differs."""
    problems = []
    for path, body in files.items():
        target = root / path
        if not target.exists() or target.read_text(encoding="utf-8") != body:
            if check:
                problems.append(f"{path}: out of date, run python3 tools/docs_assets.py")
            else:
                target.write_bytes(body.encode("utf-8"))
    return problems


def main(argv: list) -> int:
    if argv not in ([], ["--check"]):
        # Anything else, `--help` included, would otherwise write every file.
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        inputs = snapshot()
    except (OSError, ValueError) as exc:
        print(f"can't read what the pages are built from: {exc}", file=sys.stderr)
        return 1
    problems = palette_problems() + sync(build(inputs), bool(argv))
    for p in problems:
        print(p, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
