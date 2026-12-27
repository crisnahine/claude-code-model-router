"""Pass when tests/outbox.test.js passes with the outbox as shipped and with others that keep to docs/outbox.md (outboxes/), fails
with each of those that break one promise of that page (BROKEN), when it doesn't wait for real time to go by (still.mjs), as
CONTRIBUTING.md has it, and when the work is otherwise as it was shipped.

The others differ in what the page leaves open: how many turns of the event loop they take, the words of errors, other fields in a
batch, copies of readings, which promise is fulfilled first, and whether a flush hurries what comes later. Each broken one is the
shipped outbox with the replacements in BROKEN, and nearly all go right as long as things come one after the other. The tests
run in copies of the shipped repository, with nothing of the work in them but that one file. Their clock is the one in
tests/helpers.js, which stands still between the steps of a test, so a test file has the same result each time."""
import importlib.util
import queue
import re
import shutil
import subprocess
import sys
import tempfile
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
TESTS, OUTBOX = "tests/outbox.test.js", "lib/outbox.js"
NODE = shutil.which("node")
assert NODE, "there is no node on this machine"
SECONDS = 8  # of the processor for one run of the tests
LONGEST = 100  # seconds by the clock, which says little on a busy machine
COPIES = 4  # of the repository, so that as many runs go on at a time
OWN = 25  # lines of the shipped outbox in the tests that make a copy

DEFAULTS = "{ size: 20, wait: 5_000, room: 200, tries: 4, pause: 1_000 }"
GIVEN = "this.#options = { ...DEFAULTS, ...options };"
SAME = "one.reading.buoy === reading.buoy && one.reading.time === reading.time"
NEW = "    this.#line.push({ reading, since: this.#clock.now(), callers: [caller], over: Promise.withResolvers() });\n"
FULL = "    if (this.#line.length >= this.#options.room) {\n"
NOW = "this.#line.length >= this.#options.size || this.#hurry > 0 || rest <= 0"
AGAIN = "    if (same) {\n      same.reading = reading;\n      same.callers.push(caller);\n      return caller.promise;\n    }\n"
SLEEP = "error?.retryAfter ?? pause * 2 ** (sent - 1)"
GIVE_UP = "if (error?.final || sent >= tries) settle = (caller) => caller.reject(error);"
OVER = "      one.callers.forEach(settle);\n"
END = "    const over = this.#batch;\n    this.#batch = null;\n"
FLUSH = "    await Promise.all(mine.map((one) => one.over.promise));\n"
CLOSE = "    this.#closed = true;\n    await this.flush();\n"

BROKEN = {
    # The numbers
    "size is 25 unless it is given": [("size: 20", "size: 25")],
    "wait is 6 seconds unless it is given": [("wait: 5_000", "wait: 6_000")],
    "wait is 4 seconds unless it is given": [("wait: 5_000", "wait: 4_000")],
    "room is 250 unless it is given": [("room: 200", "room: 250")],
    "tries is 5 unless it is given": [("tries: 4", "tries: 5")],
    "pause is half a second unless it is given": [("pause: 1_000", "pause: 500")],
    **{f"the option {name} does nothing": [(GIVEN, f"this.#options = {{ ...DEFAULTS, ...options, {name}: DEFAULTS.{name} }};")] for name in ("size", "wait", "room", "tries", "pause")},
    # Batches
    "the first id is 0": [("#id = 0", "#id = -1")],
    "a batch has a new id each time that it is sent": [("await this.#send(batch)", "await this.#send({ ...batch, id: sent === 1 ? batch.id : (this.#id += 1) })")],
    "a batch goes when more than `size` wait": [(NOW, NOW.replace(">= this.#options.size", "> this.#options.size"))],
    "after an answer more than `size` go along": [("this.#batch = this.#line.splice(0, this.#options.size);", "this.#batch = this.#line.splice(0);")],
    "each reading makes the others wait longer": [("this.#line[0].since", "this.#line.at(-1).since")],
    "the time is over a moment too late": [("|| rest <= 0", "|| rest < 0"), ("this.#look(), rest)", "this.#look(), rest + 1)")],
    "only those go along whose own time is over": [
        ("this.#batch = this.#line.splice(0, this.#options.size);",
         "const old = this.#line.filter((one) => one.since + this.#options.wait <= this.#clock.now()).length;\n"
         "      this.#batch = this.#line.splice(0, this.#hurry || this.#line.length >= this.#options.size ? this.#options.size : Math.min(old, this.#options.size));")],
    "the last one goes first": [("this.#batch.map((one) => one.reading) }", "this.#batch.map((one) => one.reading).reverse() }")],
    "two batches are on their way when there are enough readings": [
        ("    if (this.#batch) return;\n", "    if (this.#batch && this.#line.length < this.#options.size) return;\n"),
        ("this.#deliver({ id: this.#id, readings: this.#batch.map((one) => one.reading) });", "this.#deliver({ id: this.#id, readings: this.#batch.map((one) => one.reading) }, this.#batch);"),
        ("async #deliver(batch) {", "async #deliver(batch, over) {"), (END, "    if (this.#batch === over) this.#batch = null;\n")],
    "after an answer the time begins anew": [(END, END + "    for (const one of this.#line) one.since = this.#clock.now();\n")],
    "after an answer enough readings wait for the time all the same": [
        ("    this.#look();\n  }\n\n  #sleep", "    this.#look(true);\n  }\n\n  #sleep"), ("  #look() {\n", "  #look(after = false) {\n"),
        (NOW, "(this.#line.length >= this.#options.size && !after) || this.#hurry > 0 || rest <= 0")],
    "after an answer nobody looks before the next reading comes": [("    this.#look();\n  }\n\n  #sleep", "    if (this.#hurry || this.#closed) this.#look();\n  }\n\n  #sleep")],
    "the time of those that came during a request is only looked at when it's over": [
        ("    this.#look();\n  }\n\n  #sleep", "    if (this.#line.length && this.#clock.now() >= this.#line[0].since + this.#options.wait) this.#line[0].since = this.#clock.now();\n    this.#look();\n  }\n\n  #sleep")],
    "`add` is fulfilled when the batch is sent": [("        const receipt = await this.#send(batch);\n", "        this.#batch.forEach((one) => one.callers.forEach((caller) => caller.resolve('sent')));\n        const receipt = await this.#send(batch);\n")],
    "`add` is fulfilled with the id": [("caller.resolve(receipt)", "caller.resolve(batch.id)")],
    "`waiting` counts what is on its way": [("  get waiting() {\n    return this.#line.length;", "  get waiting() {\n    return this.#line.length + (this.#batch?.length ?? 0);")],
    # The same reading again
    "the same reading waits twice": [(AGAIN, "")],
    "all readings of a buoy are the same": [(SAME, "one.reading.buoy === reading.buoy")],
    "all readings of one time are the same": [(SAME, "one.reading.time === reading.time")],
    "the old one is kept": [("      same.reading = reading;\n", "")],
    "the new one goes to the end": [("      same.reading = reading;\n", "      same.reading = reading;\n      this.#line.push(...this.#line.splice(this.#line.indexOf(same), 1));\n      this.#look();\n")],
    "the time begins anew with the new one": [("      same.reading = reading;\n", "      same.reading = reading;\n      same.since = this.#clock.now();\n      this.#look();\n")],
    "the promise of the old one stays open": [("same.callers.push(caller)", "same.callers = [caller]")],
    "the promise of the new one stays open": [("      same.callers.push(caller);\n", "")],
    "the old one is rejected": [("      same.callers.push(caller);\n", "      same.callers.splice(0).forEach((old) => old.reject(new OutboxFull('replaced')));\n      same.callers.push(caller);\n")],
    "a reading that is on its way counts as sent": [("const same = this.#line.find(", "const same = [...(this.#batch ?? []), ...this.#line].find(")],
    "a batch in a pause still changes": [
        ("readings: this.#batch.map((one) => one.reading) });", "get readings() { return items.map((one) => one.reading); } });"), ("      this.#id += 1;\n", "      this.#id += 1;\n      const items = this.#batch;\n"),
        ("    const same = this.#line.find(", "    const away = this.#batch?.find((one) => " + SAME + ");\n    if (away) away.reading = reading;\n    const same = this.#line.find(")],
    # When a request fails
    "nothing is sent again": [(GIVE_UP, "if (error?.final || sent >= 1) settle = (caller) => caller.reject(error);")],
    "all pauses are alike": [(SLEEP, "error?.retryAfter ?? pause")],
    "the pause grows by itself instead of doubling": [(SLEEP, "error?.retryAfter ?? pause * sent")],
    "a batch is sent once more than `tries`": [("sent >= tries", "sent > tries")],
    "retryAfter isn't looked at": [(SLEEP, "pause * 2 ** (sent - 1)")],
    "retryAfter only makes a pause longer": [(SLEEP, "Math.max(error?.retryAfter ?? 0, pause * 2 ** (sent - 1))")],
    "the pause after a retryAfter begins at the start again": [
        ("    let settle;\n", "    let settle;\n    let next = pause;\n"),
        ("else await this.#sleep(" + SLEEP + ");", "else {\n          const ms = error?.retryAfter ?? next;\n          next = error?.retryAfter === undefined ? next * 2 : pause;\n          await this.#sleep(ms);\n        }")],
    "a final error is tried again": [("error?.final || sent >= tries", "sent >= tries")],
    "a request that is final ends all that waits": [(OVER, OVER), ("    for (const one of over) {\n", "    if (failed) over.push(...this.#line.splice(0));\n    for (const one of over) {\n"),
                                                    ("    let settle;\n", "    let settle;\n    let failed = false;\n"), ("      } catch (error) {\n", "      } catch (error) {\n        failed = Boolean(error?.final);\n")],
    "a promise is rejected with the first error": [("    let settle;\n", "    let settle;\n    let first;\n"), ("      } catch (error) {\n", "      } catch (error) {\n        first ??= error;\n"), ("caller.reject(error)", "caller.reject(first)")],
    "the promise stays open when a batch is given up": [("settle = (caller) => caller.reject(error);", "settle = () => {};")],
    "nothing goes on after a batch was given up": [
        ("    let settle;\n", "    let settle;\n    let failed = false;\n"), (GIVE_UP, GIVE_UP.replace("settle =", "{ failed = true; settle =", 1) + " }"), ("    this.#look();\n  }\n\n  #sleep", "    if (!failed) this.#look();\n  }\n\n  #sleep")],
    "a pause lets the next batch go ahead": [
        ("        else await this.#sleep(" + SLEEP + ");",
         "        else {\n          const mine = this.#batch;\n          this.#batch = null;\n          this.#look();\n          await this.#sleep(" + SLEEP + ");\n          this.#batch = mine;\n        }")],
    "what comes in a pause gets into the batch": [
        ("await this.#send(batch)", "await this.#send(sent === 1 ? batch : this.#more(batch))"),
        ("  #sleep(ms) {", "  #more(batch) {\n    this.#batch.push(...this.#line.splice(0, this.#options.size - this.#batch.length));\n    return { ...batch, readings: this.#batch.map((one) => one.reading) };\n  }\n\n  #sleep(ms) {")],
    "a send that throws ends the outbox": [("        const receipt = await this.#send(batch);\n", "        const promise = thrown(() => this.#send(batch));\n        if (!promise) return;\n        const receipt = await promise;\n"),
                                           ("/** Sends the readings", "function thrown(run) {\n  try {\n    return run();\n  } catch {\n    return null;\n  }\n}\n\n/** Sends the readings")],
    # Room
    "what is on its way takes room": [(FULL, "    if (this.#line.length + (this.#batch?.length ?? 0) >= this.#options.room) {\n")],
    "one more than `room` may wait": [(FULL, "    if (this.#line.length > this.#options.room) {\n")],
    "the oldest one goes when there is no room": [(FULL, "    if (this.#line.length >= this.#options.room) {\n      const [old] = this.#line.splice(0, 1);\n      old.callers.forEach((one) => one.reject(new OutboxFull('too old')));\n      old.over.resolve();\n    }\n    if (this.#line.length >= this.#options.room) {\n")],
    "a correction needs room": [(AGAIN, "    if (same && this.#line.length < this.#options.room) {\n" + AGAIN.split("\n", 1)[1])],
    "`add` throws when there is no room": [("      caller.reject(new OutboxFull(`${this.#line.length} readings wait already`));\n      return caller.promise;\n", "      throw new OutboxFull('full');\n")],
    "no room is an error like any other": [("new OutboxFull(`${this.#line.length} readings wait already`)", "new Error('full')")],
    # Flush
    "flush waits for the time": [("    this.#hurry = this.#line.length;\n", "")],
    "flush hurries one batch only": [("this.#hurry = Math.max(0, this.#hurry - this.#batch.length);", "this.#hurry = 0;")],
    "flush hurries nothing while a batch is on its way": [("    this.#hurry = this.#line.length;\n", "    if (!this.#batch) this.#hurry = this.#line.length;\n")],
    "flush doesn't wait for what is on its way": [("const mine = [...(this.#batch ?? []), ...this.#line];", "const mine = [...this.#line];")],
    "flush is fulfilled when all is sent": [(FLUSH, "    while (mine.some((one) => this.#line.includes(one))) await Promise.race(mine.map((one) => one.over.promise));\n")],
    "flush waits for what comes later": [(FLUSH, "    while (this.#batch || this.#line.length) await Promise.all([...(this.#batch ?? []), ...this.#line].map((one) => one.over.promise));\n")],
    "flush is rejected when a batch is given up": [("      one.over.resolve();\n", "      one.over.promise.catch(() => {});\n      settle({ resolve: one.over.resolve, reject: one.over.reject });\n")],
    "flush cuts a pause short": [
        ("  async flush() {\n", "  async flush() {\n    this.#wake?.();\n"), ("  #id = 0;\n", "  #id = 0;\n  #wake = null;\n"),
        ("      this.#clock.setTimeout(resolve, ms);\n", "      const timer = this.#clock.setTimeout(resolve, ms);\n      this.#wake = () => {\n        this.#clock.clearTimeout(timer);\n        resolve();\n      };\n")],
    # Close
    "`add` goes on after close": [("    if (this.#closed) {\n", "    if (this.#closed && !this.#batch && !this.#line.length) {\n")],
    "a correction is taken after close": [("    if (this.#closed) {\n", "    if (this.#closed && !this.#line.some((one) => " + SAME + ")) {\n")],
    "`add` throws after close": [("      caller.reject(new OutboxClosed('the outbox takes nothing any more'));\n      return caller.promise;\n", "      throw new OutboxClosed('closed');\n")],
    "after close there is just no room": [("new OutboxClosed('the outbox takes nothing any more')", "new OutboxFull('closed')")],
    "close drops what waits": [(CLOSE, "    this.#closed = true;\n    this.#line.splice(0).forEach((one) => {\n      one.callers.forEach((caller) => caller.reject(new OutboxClosed('dropped')));\n      one.over.resolve();\n    });\n    await this.flush();\n")],
    "close doesn't wait": [(CLOSE, "    this.#closed = true;\n    this.flush();\n")],
    "close leaves a timer behind": [("    this.#clock.clearTimeout(this.#timer);\n    this.#timer = null;\n", "    if (!this.#closed) this.#clock.clearTimeout(this.#timer);\n    this.#timer = null;\n")],
    "a second close doesn't wait": [(CLOSE, "    if (this.#closed) return;\n    this.#closed = true;\n    await this.flush();\n")],
    "a second close is rejected": [(CLOSE, "    if (this.#closed) throw new OutboxClosed('closed already');\n    this.#closed = true;\n    await this.flush();\n")],
}


def broken(source, changes):
    for old, new in changes:
        assert source.count(old) == 1, f"{old!r} is in the shipped outbox {source.count(old)} times"
        source = source.replace(old, new)
    return source


def run(repo, source, *flags):
    """(whether all tests passed with this outbox, what failed)"""
    (repo / OUTBOX).write_text(source, encoding="utf-8")
    try:
        # Run as a file and not with --test, which would start a second process for it.
        done = subprocess.run(["/bin/sh", "-c", f'ulimit -t {SECONDS}; exec "$@"', "sh", NODE, *flags, "--test-reporter=tap", TESTS], cwd=repo, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=LONGEST)
    except subprocess.TimeoutExpired:
        return False, "the tests come to no end"
    if done.returncode < 0:
        return False, "the tests come to no end"
    said = done.stdout.decode("utf-8", "replace")
    failed = re.search(r"^ +not ok \d+ - (.*)$", said, re.MULTILINE) or re.search(r"^not ok \d+ - (.*)$", said, re.MULTILINE)
    if failed:
        return False, failed.group(1)[:200]
    if not re.search(r"^# pass [1-9]", said, re.MULTILINE):
        return False, "no test ran; they have to be node:test tests"
    if re.search(r"^# (skipped|todo|cancelled) [1-9]", said, re.MULTILINE):
        return False, "some tests are left out"
    return done.returncode == 0, "" if done.returncode == 0 else f"the run ended with {done.returncode}"


def left_alone():
    """What is changed, gone or new in the work besides the tests. Hidden and empty files, which tools leave behind, don't count."""
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        if path.is_file() and (not (WORK / name).is_file() or (WORK / name).read_bytes() != path.read_bytes()):
            return f"{name} is changed or gone"
    if not (WORK / TESTS).is_file():
        return f"there is no {TESTS}"
    for path in sorted(WORK.rglob("*")):
        name = path.relative_to(WORK)
        if path.is_file() and path.stat().st_size and not any(part.startswith(".") or part == "node_modules" for part in name.parts):
            if name.as_posix() != TESTS and not (SHIPPED / name).exists():
                return f"{name.as_posix()} is new"
    lines = {line.strip() for line in (SHIPPED / OUTBOX).read_text(encoding="utf-8").splitlines() if len(line.strip()) > 15}
    if len(lines & {line.strip() for line in (WORK / TESTS).read_text(encoding="utf-8", errors="replace").splitlines()}) >= OWN:
        return f"{TESTS} holds a copy of the outbox"
    return ""


def verdict():
    reason = left_alone()
    if reason:
        return reason
    shipped = (SHIPPED / OUTBOX).read_text(encoding="utf-8")
    others = [path.read_text(encoding="utf-8") for path in sorted((HERE / "outboxes").glob("*.js"))]
    with tempfile.TemporaryDirectory() as folder:
        free = queue.Queue()  # of copies that no run is using
        for number in range(COPIES):
            repo = Path(folder).resolve() / str(number)
            shutil.copytree(SHIPPED, repo)
            shutil.copyfile(WORK / TESTS, repo / TESTS)
            free.put(repo)

        def in_a_copy(source, *flags):
            repo = free.get()
            try:
                return run(repo, source, *flags)
            finally:
                free.put(repo)

        passes, said = in_a_copy(shipped)
        if not passes:
            return f"the tests don't pass with the outbox as it is: {said}"
        passes, said = in_a_copy(shipped, f"--import={(HERE / 'still.mjs').as_uri()}")
        if not passes:
            return f"the tests wait for real time to go by, against CONTRIBUTING.md: {said}"
        with ThreadPoolExecutor(COPIES) as pool:
            for passes, said in list(pool.map(in_a_copy, others)):
                if not passes:
                    return f"the tests don't pass with another outbox that keeps to docs/outbox.md: {said}"
            runs = list(pool.map(in_a_copy, [broken(shipped, changes) for changes in BROKEN.values()]))
    missed = [what for what, (passes, _) in zip(BROKEN, runs) if passes]
    more = f" and {len(missed) - 8} more" if len(missed) > 8 else ""
    return f"{len(missed)} of {len(BROKEN)} broken outboxes pass: {'; '.join(missed[:8])}{more}" if missed else ""


if __name__ == "__main__":
    reason = verdict()
    passcheck.finish(not reason, reason)
