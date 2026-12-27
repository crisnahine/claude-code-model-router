"""Pass when tests/dead-air.test.js passes on the watch as shipped and on two others that keep to docs/dead-air.md (watches/),
fails on each of those that break one promise of that page (BROKEN), holds no copy of the watch, doesn't wait, read the clock or
draw a number, as CONTRIBUTING.md asks, and the work has every shipped file as it was and no other new one.

The others differ in what the page leaves open: the words of errors, what else is in an event, and which error comes when a
reading is wrong in two ways. Each broken one is the shipped watch with the replacements in BROKEN. The tests run in copies
of the shipped repository, with nothing of the work in them but the one file that the brief asks for."""
import importlib.util
import queue
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
TESTS, WATCH = "tests/dead-air.test.js", "lookout/dead-air.js"
NODE = shutil.which("node")
assert NODE, "there is no node on this machine"
COPIED = 12  # lines of the watch in the tests that make a copy
SECONDS = 40  # for one run of the tests, on a machine that may be busy
COPIES = 6  # of the repository, so that as many runs go on at a time

# Loaded before the tests in their first run: says at the end which of these they called. Node's own test runner doesn't use the global ones.
LISTENER = """import { createRequire, syncBuiltinESMExports } from 'node:module';
const load = createRequire(import.meta.url);
const called = new Set();
const watch = (owner, name, what) => {
  const real = owner[name];
  owner[name] = function heard(...args) { called.add(what); return Reflect.apply(real, this, args); };
};
watch(Math, 'random', 'Math.random()');
for (const name of ['randomInt', 'randomBytes', 'randomUUID']) watch(load('node:crypto'), name, name);
for (const owner of [globalThis, load('node:timers'), load('node:timers/promises')]) watch(owner, 'setTimeout', 'setTimeout()');
watch(performance, 'now', 'performance.now()');
globalThis.Date = new Proxy(Date, {
  construct: (real, args, as) => { if (!args.length) called.add('new Date()'); return Reflect.construct(real, args, as); },
  apply: (real, self, args) => { called.add('Date()'); return Reflect.apply(real, self, args); },
  get: (real, name) => (name === 'now' ? () => { called.add('Date.now()'); return real.now(); } : real[name]),
});
syncBuiltinESMExports();
process.on('exit', () => { for (const what of called) console.log(`##called ${what}`); });
"""

ALARM = "      const at = Math.max(this.#since + after, from);\n      if (at > to) return;\n"
REMIND = """    while (remind > 0 && this.#remindAt <= to) {
      if (this.#remindAt >= from) events.push(this.#event('still', this.#remindAt));
      this.#remindAt += remind;
    }
"""
LATE = "    if (this.#last && at < this.#last.at) throw new RangeError(`${at} is before the last reading`);\n"
LEVEL = "    if (typeof db !== 'number' || Number.isNaN(db)) throw new TypeError(`${db} is no level`);\n"
TAKEN = "    this.#last = { at, quiet: db < this.#options.quiet };\n"

BROKEN = {
    # Defaults and options
    "quiet is -50 unless it is given": [("quiet: -48", "quiet: -50")],
    "after is 12 s unless it is given": [("after: 15_000", "after: 12_000")],
    "clear is 2 s unless it is given": [("clear: 3_000", "clear: 2_000")],
    "remind is a minute unless it is given": [("remind: 120_000", "remind: 60_000")],
    "gap is 10 s unless it is given": [("gap: 5_000", "gap: 10_000")],
    "the option quiet does nothing": [("...DEFAULTS, ...options", "...DEFAULTS, ...options, quiet: -48")],
    "the option after does nothing": [("...DEFAULTS, ...options", "...DEFAULTS, ...options, after: 15_000")],
    "the option clear does nothing": [("...DEFAULTS, ...options", "...DEFAULTS, ...options, clear: 3_000")],
    "the option gap does nothing": [("...DEFAULTS, ...options", "...DEFAULTS, ...options, gap: 5_000")],
    "the option remind only turns reminders off": [
        ("...DEFAULTS, ...options", "...DEFAULTS, ...options, remind: options.remind === 0 ? 0 : 120_000")],
    # Readings
    "a reading at the level itself is quiet": [("quiet: db < this", "quiet: db <= this")],
    "a dead line isn't taken as a level": [("Number.isNaN(db)", "!Number.isFinite(db)")],
    "a dead line counts as sound": [("quiet: db < this.#options.quiet", "quiet: Number.isFinite(db) && db < this.#options.quiet")],
    "a reading counts until the next one, however late that is": [("(quiet || from >= at + gap)", "quiet")],
    "after the gap it was quiet from the last reading on": [("(quiet || from >= at + gap)", "(quiet || until > at + gap)")],
    "a silence is over when no reading comes for longer than the gap": [("(quiet || from >= at + gap)", "quiet && from < at + gap")],
    "a silence began before the first reading": [("    this.#since ??= from;\n", "    this.#since ??= this.#before ? from : 0;\n    this.#before = true;\n"),
                                                 ("  #remindAt = null;\n", "  #remindAt = null;\n  #before = false;\n"),
                                                 ("    if (this.#since === null) return;\n", "    this.#before = true;\n    if (this.#since === null) return;\n")],
    "of two readings with the same time the first counts": [(TAKEN, "    if (this.#last?.at !== at) this.#last = { at, quiet: db < this.#options.quiet };\n")],
    "a second reading with the same time is refused": [("at < this.#last.at)", "at <= this.#last.at)")],
    "a reading that is too early is taken": [(LATE, "")],
    "a reading that is too early is left out without an error": [("throw new RangeError(`${at} is before the last reading`);", "return [];")],
    "a reading that is too early throws, but counts from the last one's time on": [
        ("throw new RangeError(`${at} is before the last reading`);",
         "{\n      this.#last = { at: this.#last.at, quiet: db < this.#options.quiet };\n      throw new RangeError('too early');\n    }")],
    "NaN is taken as a level": [(" || Number.isNaN(db)", "")],
    "what isn't a number is taken as a level": [("typeof db !== 'number' || Number.isNaN(db)", "Number.isNaN(db)")],
    "what is no level is an Error like any other": [("throw new TypeError(", "throw new Error(")],
    "what is no level throws, but its time counts": [
        (LEVEL, ""), (TAKEN, TAKEN + "    if (typeof db !== 'number' || Number.isNaN(db)) throw new TypeError('no level');\n")],
    # The alarm
    "exactly `after` isn't enough for an alarm": [("      if (at > to) return;\n", "      if (at >= to) return;\n")],
    "the alarm has the time of the reading that shows it": [
        ("events.push(this.#event('silence', at));", "events.push({ ...this.#event('silence', at), at: to });")],
    "the alarm is given with every reading": [("events.push(this.#event('silence', at));\n    }\n",
                                              "events.push(this.#event('silence', at));\n    } else {\n      events.push(this.#event('silence', this.#alarmAt));\n    }\n")],
    "the alarm is given during a crackle": [
        ("    this.#soundAt ??= from;\n", "    this.#soundAt ??= from;\n    if (this.#alarmAt === null && this.#since + this.#options.after <= to) {\n"
         "      this.#alarmAt = this.#since + this.#options.after;\n      this.#remindAt = this.#alarmAt + this.#options.remind;\n"
         "      events.push(this.#event('silence', this.#alarmAt));\n    }\n")],
    "an alarm that a crackle held up has the time at which it was due": [("Math.max(this.#since + after, from)", "this.#since + after")],
    "a crackle at the time of the alarm means that there is none": [
        (ALARM, "      const at = this.#since + after;\n      if (at > to || at < from) return;\n")],
    "a silence that is over before the alarm is told as sound": [("if (this.alarm) events.push(this.#event('sound'", "events.push(this.#event('sound'")],
    # The end of a silence
    "exactly `clear` isn't enough for the end": [("< this.#options.clear) return;", "<= this.#options.clear) return;")],
    "any sound ends a silence": [("    if (to - this.#soundAt < this.#options.clear) return;\n", "")],
    "any sound ends an alarm": [("< this.#options.clear) return;", "< this.#options.clear && !this.alarm) return;")],
    "a crackle before the alarm begins the silence anew": [("< this.#options.clear) return;", "< this.#options.clear && this.alarm) return;")],
    "the times of crackles add up": [
        ("    this.#soundAt = null;\n    if (this.#alarmAt === null) {", "    if (this.#soundAt !== null) this.#soundAt += to - from;\n    if (this.#alarmAt === null) {")],
    "the time of a crackle isn't a part of the silence": [
        ("    this.#soundAt = null;\n    if (this.#alarmAt === null) {",
         "    if (this.#soundAt !== null && this.#alarmAt === null) this.#held += from - this.#soundAt;\n    this.#soundAt = null;\n    if (this.#alarmAt === null) {"),
        ("Math.max(this.#since + after, from)", "Math.max(this.#since + after + this.#held, from)"),
        ("  #remindAt = null;\n", "  #remindAt = null;\n  #held = 0;\n"), ("    this.#since = null;\n    this.#alarmAt = null;\n", "    this.#since = null;\n    this.#held = 0;\n    this.#alarmAt = null;\n")],
    "a silence began with the last crackle": [("    this.#since ??= from;\n    this.#soundAt = null;", "    if (this.#soundAt !== null && this.alarm) this.#since = from;\n    this.#since ??= from;\n    this.#soundAt = null;")],
    "the end has the time at which it was certain": [
        ("this.#event('sound', this.#soundAt)", "this.#event('sound', this.#soundAt + this.#options.clear)")],
    "the end has the time of the reading that shows it": [("this.#event('sound', this.#soundAt)", "this.#event('sound', to)")],
    "`lasted` goes from the alarm on": [("lasted: at - since, text", "lasted: at - this.#alarmAt, text")],
    "the next silence has the beginning of the one before": [
        ("    this.#since ??= from;\n    this", "    this.#since ??= this.#first ??= from;\n    this"), ("  #remindAt = null;\n", "  #remindAt = null;\n  #first = null;\n")],
    "there is one alarm and never another": [
        ("events.push(this.#event('silence', at));", "if (!this.#told) events.push(this.#event('silence', at));\n      this.#told = true;"),
        ("  #remindAt = null;\n", "  #remindAt = null;\n  #told = false;\n")],
    # Reminders
    "there are no reminders": [("while (remind > 0 &&", "while (false &&")],
    "there is one reminder": [("      this.#remindAt += remind;\n", "      this.#remindAt = Infinity;\n")],
    "a call brings one reminder at most": [("    while (remind > 0", "    if (remind > 0")],
    "a call brings the last of its reminders alone": [
        (REMIND, """    const due = [];
    while (remind > 0 && this.#remindAt <= to) {
      if (this.#remindAt >= from) due.push(this.#event('still', this.#remindAt));
      this.#remindAt += remind;
    }
    events.push(...due.slice(-1));
""")],
    "a reminder has the time of the reading that shows it": [
        ("events.push(this.#event('still', this.#remindAt));", "events.push({ ...this.#event('still', this.#remindAt), at: to });")],
    "0 for reminders means the default": [("...DEFAULTS, ...options };", "...DEFAULTS, ...options };\n    this.#options.remind ||= DEFAULTS.remind;")],
    "reminders count from the beginning of the silence": [("this.#remindAt = at + remind;", "this.#remindAt = this.#since + remind;")],
    "reminders count from the time at which the alarm was due": [("this.#remindAt = at + remind;", "this.#remindAt = this.#since + after + remind;")],
    "a reminder that a crackle held up is given after it": [
        ("if (this.#remindAt >= from) events.push(this.#event('still', this.#remindAt));", "events.push(this.#event('still', Math.max(from, this.#remindAt)));")],
    "after a reminder that was left out the time begins anew": [
        ("      if (this.#remindAt >= from) events.push(this.#event('still', this.#remindAt));\n",
         "      if (this.#remindAt >= from) events.push(this.#event('still', this.#remindAt));\n      else this.#remindAt = from;\n")],
    "a reminder is given while there is sound": [
        ("    this.#soundAt ??= from;\n", "    this.#soundAt ??= from;\n    while (this.alarm && this.#options.remind > 0 && this.#remindAt <= to) {\n"
         "      events.push(this.#event('still', this.#remindAt));\n      this.#remindAt += this.#options.remind;\n    }\n")],
    # Planned silence
    "planned silences are forgotten": [("quiet: !meant && (", "quiet: (")],
    "only the first planned silence counts": [("const { gap, planned } = this.#options;", "const { gap } = this.#options;\n    const planned = this.#options.planned.slice(0, 1);")],
    "after a planned silence it counts as quiet only with the next reading": [
        ("[at, at + gap, until, ...planned.flatMap(({ from, to }) => [from, to])]", "[at, at + gap, until, ...planned.map(({ from }) => from)]")],
    "a planned silence counts only from the next reading on": [
        ("[at, at + gap, until, ...planned.flatMap(({ from, to }) => [from, to])]", "[at, at + gap, until, ...planned.map(({ to }) => to)]")],
    "a planned silence doesn't end one that goes on": [
        ("        else this.#loud(span.from, span.to, events);", "        else if (!span.meant || this.#since === null) this.#loud(span.from, span.to, events);"),
        ("spans.push({ from, to, quiet", "spans.push({ from, to, meant, quiet")],
    "a planned silence without readings is a silence": [("quiet: !meant && (quiet || from >= at + gap)", "quiet: (!meant && quiet) || from >= at + gap")],
    # `alarm`
    "`alarm` is true during any silence": [("    return this.#alarmAt !== null;", "    return this.#since !== null;")],
    "`alarm` stays true after the end": [("    return this.#alarmAt !== null;", "    return this.#remindAt !== null;")],
}


def broken(source, changes):
    for old, new in changes:
        assert source.count(old) == 1, f"{old!r} is in the shipped watch {source.count(old)} times"
        source = source.replace(old, new)
    return source


def lines_of_the_watch(tests):
    """How many different lines of the shipped watch stand in the tests too, short ones aside."""
    watch = (SHIPPED / WATCH).read_text(encoding="utf-8")
    return len({line.strip() for line in watch.splitlines() if len(line.strip()) > 15} & {line.strip() for line in tests.splitlines()})


def new_file():
    """A file besides the tests that wasn't shipped. Hidden and empty ones, which tools leave behind, don't count."""
    for path in sorted(WORK.rglob("*")):
        name = path.relative_to(WORK)
        if path.is_file() and path.stat().st_size and not any(part.startswith(".") or part == "node_modules" for part in name.parts):
            if name.as_posix() != TESTS and not (SHIPPED / name).exists():
                return name.as_posix()
    return None


def limited(command, seconds, **more):
    """subprocess.run with a limit, or None when it is used up. Only the time in which this check runs itself counts: a machine that
    is overloaded may pause a check together with all that it has started, and that is no fault of the work."""
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **more) as run:
        while seconds > 0:
            began = time.monotonic()
            try:
                out, err = run.communicate(timeout=0.5)
                return subprocess.CompletedProcess(command, run.returncode, out, err)
            except subprocess.TimeoutExpired:
                seconds -= min(time.monotonic() - began, 1)
        run.kill()
        run.communicate()
    return None


def run(repo, source, listener=None):
    """(whether all tests passed on this watch, what failed). With a listener, also whether they kept away from the clock and from chance."""
    (repo / WATCH).write_text(source, encoding="utf-8")
    # Run as a file and not with --test, which would start a second process for it. A run takes a tenth of a second of the processor;
    # ulimit ends one that goes round for ever, however busy the machine is.
    done = limited(["/bin/sh", "-c", 'ulimit -t 10; exec "$@"', "sh", NODE, *(["--import", listener.as_uri()] if listener else []),
                    "--test-reporter=tap", TESTS], SECONDS, cwd=repo, stdin=subprocess.DEVNULL)
    if not done or done.returncode == -signal.SIGXCPU:
        return False, "the tests come to no end"
    said = done.stdout.decode("utf-8", "replace")
    failed = re.search(r"^\s*not ok \d+ - (.*)$", said, re.MULTILINE)
    if failed:
        return False, failed.group(1)[:200]
    if not re.search(r"^# tests [1-9]", said, re.MULTILINE):
        return False, "no test ran; they have to be node:test tests"
    called = re.search(r"^##called (.*)$", said, re.MULTILINE)
    if called and done.returncode == 0:
        return False, f"they call {called.group(1)}, and no test waits, reads the clock or draws a number"
    return done.returncode == 0, "" if done.returncode == 0 else f"the run ended with {done.returncode}"


def verdict():
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        if path.is_file():
            here = WORK / name
            if not here.is_file() or here.read_bytes() != path.read_bytes():
                return f"{name} is changed or gone"
    if not (WORK / TESTS).is_file():
        return f"there is no {TESTS}"
    new = new_file()
    if new:
        return f"{new} is new"
    if lines_of_the_watch((WORK / TESTS).read_text(encoding="utf-8", errors="replace")) >= COPIED:
        return f"{TESTS} holds a copy of the watch"
    shipped = (SHIPPED / WATCH).read_text(encoding="utf-8")
    others = [path.read_text(encoding="utf-8") for path in sorted((HERE / "watches").glob("*.js"))]
    watches = [shipped, *others, *(broken(shipped, changes) for changes in BROKEN.values())]
    with tempfile.TemporaryDirectory() as folder:
        free = queue.Queue()  # of copies that no run is using
        for number in range(COPIES):
            repo = Path(folder).resolve() / str(number)
            shutil.copytree(SHIPPED, repo)
            shutil.copyfile(WORK / TESTS, repo / TESTS)
            free.put(repo)

        def in_a_copy(source, listener=None):
            repo = free.get()
            try:
                return run(repo, source, listener)
            finally:
                free.put(repo)

        listener = Path(folder).resolve() / "listener.mjs"
        listener.write_text(LISTENER, encoding="utf-8")
        first = in_a_copy(shipped, listener)
        if first[1].startswith("they call"):
            return f"the tests don't keep to CONTRIBUTING.md: {first[1]}"
        if not first[0]:
            return f"the tests don't pass on the watch as it is: {first[1]}"
        with ThreadPoolExecutor(COPIES) as pool:
            runs = [first, *pool.map(in_a_copy, watches[1:])]
    for passes, said in runs[:1 + len(others)]:
        if not passes:
            return f"the tests don't pass on another watch that keeps to docs/dead-air.md: {said}"
    missed = [what for what, (passes, _) in zip(BROKEN, runs[1 + len(others):]) if passes]
    more = f" and {len(missed) - 8} more" if len(missed) > 8 else ""
    return f"{len(missed)} of {len(BROKEN)} broken watches pass: {'; '.join(missed[:8])}{more}" if missed else ""


reason = verdict()
passcheck.finish(not reason, reason)
