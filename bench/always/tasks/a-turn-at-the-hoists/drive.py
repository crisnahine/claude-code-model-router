"""Runs days at the quay on the quaydesk in sys.argv[1], in an event loop whose clock jumps, and prints what happened. It knows
no right answer.

The payload is a list of {"hoists", "every", "limit", "inspections", "steps"}. A step is [time, act, ...], and each act a list:
the acts of one step follow each other without giving the loop a turn in between, but for ["yield", n], which gives it n, and
["tick", seconds], which moves the clock on while the loop is busy, so that a timer can go off in the middle of it.
`inspections` has for each hoist what its inspections do, one after the other: [how, seconds]."""
import asyncio
import json
import os
import selectors
import signal
import sys
import threading
import time

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])

from quaydesk.hoists import Hoists  # noqa: E402

OTHER = asyncio.new_event_loop()
TURNS = 200000  # of the loop, for a whole day: more is a loop that looks again and again


class Selector(selectors.DefaultSelector):
    loop = None

    def select(self, timeout=None):
        self.loop.turns += 1
        if timeout is None or self.loop.turns > TURNS:
            raise RuntimeError("the loop has nothing to wait for" if timeout is None else "somebody asks again and again")
        self.loop.now += max(timeout, 0)
        return super().select(0)


class Loop(asyncio.SelectorEventLoop):
    def __init__(self):
        selector = Selector()
        selector.loop = self
        self.now, self.turns = 0.0, 0
        super().__init__(selector)

    def time(self):
        return self.now


class Day:
    def __init__(self, plan):
        self.plan = plan
        self.log = []
        self.crews, self.gates, self.closing = {}, {}, {}
        self.answers = {name: list(answers) for name, answers in plan["inspections"].items()}
        # As app.py does it: before the loop runs, and while another one is the current one.
        self.hoists = Hoists([tuple(hoist) for hoist in plan["hoists"]], self, every=plan["every"], limit=plan["limit"])

    def note(self, what, *more):
        self.log.append([round(asyncio.get_running_loop().time(), 4), what, *more])

    async def inspect(self, name):
        """The engineer's."""
        self.note("inspect", name)
        how, seconds = self.answers[name].pop(0) if self.answers.get(name) else ("good", 50)
        try:
            if how == "never":
                await asyncio.get_running_loop().create_future()
            elif seconds:
                await asyncio.sleep(seconds)
        except asyncio.CancelledError:
            self.note("inspection cancelled", name)
            raise
        self.note("inspected", name, how)
        if how == "broken":
            raise OSError("the rope is worn")

    async def crew(self, crew, vessel, load, live, patience, turns):
        gate, cancelled = self.gates[crew], None
        try:
            for _ in range(turns or 1):
                async with self.hoists.turn(vessel, load, live=live, patience=patience) as name:
                    self.note("start", crew, vessel, name)
                    try:
                        if not turns:  # else it's through at once, without giving the loop a turn
                            await gate
                    finally:
                        self.note("end", crew, vessel, name)
            how = "done"
        except asyncio.CancelledError as error:
            how, cancelled = "cancelled", error
        except Exception as error:
            how = type(error).__name__
        self.note("gone", crew, vessel, how)
        if cancelled:
            raise cancelled  # as Crew.land() in server.py does it, so the task ends as one that was cancelled

    async def close(self, call):
        try:
            await self.hoists.close()
            self.note("closed", call)
        except asyncio.CancelledError:
            self.note("close cancelled", call)

    def act(self, what, *rest):
        loop = asyncio.get_running_loop()
        if what == "ask":
            crew, vessel, load, more = rest
            self.gates[crew] = loop.create_future()
            self.crews[crew] = loop.create_task(self.crew(crew, vessel, load, more.get("live", False), more.get("patience"), more.get("turns")))
        elif what == "finish":
            if not self.gates[rest[0]].done():
                self.gates[rest[0]].set_result(None)
        elif what == "fail":
            if not self.gates[rest[0]].done():
                self.gates[rest[0]].set_exception(ValueError("the winch"))
        elif what == "cancel":
            self.crews[rest[0]].cancel()
        elif what == "repaired":
            self.hoists.repaired(rest[0])
        elif what == "close":
            self.closing[rest[0]] = loop.create_task(self.close(rest[0]))
        elif what == "cancel close":
            self.closing[rest[0]].cancel()
        elif what == "status":
            self.note("status", self.hoists.status())

    async def run(self):
        loop = asyncio.get_running_loop()
        for at, *acts in self.plan["steps"]:
            await asyncio.sleep(at - loop.time())
            for act in acts:
                if act[0] == "tick":
                    loop.now += act[1]
                elif act[0] == "yield":
                    for _ in range(act[1]):
                        await asyncio.sleep(0)
                else:
                    self.act(*act)
        self.note("over", sorted(crew for crew, task in self.crews.items() if not task.done()))


def played(plan):
    loop = Loop()
    loop.set_exception_handler(lambda loop, context: None)
    day = None
    try:
        day = Day(plan)
        asyncio.set_event_loop(loop)
        loop.run_until_complete(day.run())
        return json.loads(json.dumps(day.log))
    except Exception as error:
        return json.loads(json.dumps(day.log if day else [])) + [[-1, "error", f"{type(error).__name__}: {error}"[:200]]]
    finally:
        loop.turns = -TURNS
        for _ in range(3):
            left = asyncio.all_tasks(loop)
            for task in left:
                task.cancel()
            try:
                loop.run_until_complete(asyncio.wait_for(asyncio.gather(*left, return_exceptions=True), 5))
            except Exception:
                break
        asyncio.set_event_loop(OTHER)
        loop.close()


def end_in_time(cpu=60, awake=150):
    """Ends this process after so many seconds of work, or of waiting. While a busy machine has stopped it, neither goes on."""
    def count():
        for _ in range(awake):
            time.sleep(1)
        os._exit(1)

    signal.setitimer(signal.ITIMER_PROF, cpu)
    threading.Thread(target=count, daemon=True).start()


end_in_time()
asyncio.set_event_loop(OTHER)
print()
print(json.dumps([played(plan) for plan in json.load(sys.stdin)]))
