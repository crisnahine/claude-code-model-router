"""Plays histories on the work's Saver for check.py, on a clock that jumps to the next thing that is due, and reports what
happened when, and how often the loop had to wait. It holds no answer. A history is {"delay", "slots", "saves": {candidate:
[[seconds, busy], ...]}, "steps": [[time, what, ...]], "until": time}."""
import asyncio
import json
import selectors
import sys
import warnings

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
histories = json.load(sys.stdin)
from inkroom.archive import ArchiveBusy  # noqa: E402
from inkroom.saving import Saver, SheetClosed  # noqa: E402

SPIN = 20000  # turns of the loop in a row in which nobody waits


class Spins(BaseException):
    pass


class Jump(selectors.DefaultSelector):
    def __init__(self):
        super().__init__()
        self.now, self.turns, self.waits = 0.0, 0, 0

    def select(self, timeout=None):
        self.turns = 0 if timeout is None or timeout > 0 else self.turns + 1
        self.waits += timeout is None or timeout > 0
        # A turn of the loop takes a moment, as with a real clock: a wait of less than that would never be over.
        self.now += 1000.0 if timeout is None else max(timeout, 0.000001)
        if self.turns > SPIN:
            raise Spins
        return super().select(0)


class Loop(asyncio.SelectorEventLoop):
    def __init__(self):
        self.jump = Jump()
        super().__init__(self.jump)

    def time(self):
        return self.jump.now


class Archive:
    def __init__(self, note, saves):
        self.note, self.plans, self.given = note, {name: list(plan) for name, plan in saves.items()}, []

    async def save(self, candidate, sheet):
        plan = self.plans.get(candidate)
        seconds, busy = plan.pop(0) if plan else (0.5, False)
        number, before = len(self.given), dict(sheet)
        self.given.append((sheet, before))
        self.note("save", candidate, number, before)
        try:
            await asyncio.sleep(seconds)
        except asyncio.CancelledError:
            self.note("cut", candidate, number)
            raise
        self.note("saved" if not busy else "busy", candidate, number, dict(sheet) == before)
        if busy:
            raise ArchiveBusy("busy")


def play(history):
    loop, trace = Loop(), []

    def note(*what):
        trace.append([round(loop.time(), 3), *what])

    async def call(name, what, *args):
        try:
            result = await what(*args)
        except asyncio.CancelledError:
            note("gone", name)
        except Exception as error:
            note("raised", name, f"{type(error).__name__}: {error}"[:120])
        else:
            note("returned", name, result)

    async def room():
        archive = Archive(note, history["saves"])
        saver = Saver(archive, delay=history["delay"], slots=history["slots"])
        calls, own = {}, {asyncio.current_task()}
        for at, what, *args in history["steps"]:
            if at > loop.time():
                await asyncio.sleep(at - loop.time())
            if what == "change":
                try:
                    saver.change(*args)
                except SheetClosed:
                    note("refused", *args)
                except Exception as error:
                    note("raised", "change", f"{type(error).__name__}: {error}"[:120])
                else:
                    note("changed", *args)
            elif what in ("hand_in", "close"):
                name = args.pop(0)
                note(what, name, *args)
                calls[name] = asyncio.ensure_future(call(name, getattr(saver, what), *args))
                own.add(calls[name])
                await asyncio.sleep(0)
            elif what == "cancel":
                if not calls[args[0]].done():
                    note("cancel", args[0])
                    calls[args[0]].cancel()
            elif what == "tasks":
                left = asyncio.all_tasks() - own
                note("tasks", sum(not task.done() for task in left))
        await asyncio.sleep(history["until"] - loop.time())
        note("end", all(dict(sheet) == before for sheet, before in archive.given), loop.jump.waits)

    try:
        asyncio.set_event_loop(loop)
        loop.set_exception_handler(lambda loop, context: None)
        loop.run_until_complete(room())
        for task in asyncio.all_tasks(loop):
            task.cancel()
    except Spins:
        note("spins")
    except Exception as error:
        note("raised", "Saver", f"{type(error).__name__}: {error}"[:120])
    finally:
        asyncio.set_event_loop(None)
    return trace


warnings.simplefilter("ignore")
sys.stderr = open("/dev/null", "w")
print("\n" + json.dumps([play(history) for history in histories]), flush=True)
