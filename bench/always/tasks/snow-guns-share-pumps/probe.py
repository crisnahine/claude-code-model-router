"""Plays scenarios on the work in sys.argv[1], on a clock of its own that jumps to whatever is due next, and prints what
could be seen after each step. So every scenario goes the same way each time. It knows no right answer."""
import asyncio
import json
import logging
import resource
import selectors
import sys

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
resource.setrlimit(resource.RLIMIT_CPU, (40, 40))  # so a loop without an end does end, however busy the machine is
logging.disable(logging.CRITICAL)  # what a task leaves behind is seen in the outcomes


class Jumping(selectors.DefaultSelector):
    now = 0.0

    def select(self, timeout=None):
        ready = super().select(0)
        if not ready:
            if timeout is None:
                raise RuntimeError("nothing is due any more")
            self.now += timeout
        return ready


class Loop(asyncio.SelectorEventLoop):
    def __init__(self):
        self.jumping = Jumping()
        super().__init__(self.jumping)

    def time(self):
        return self.jumping.now


async def until(moment):
    loop = asyncio.get_running_loop()
    due = loop.create_future()
    loop.call_at(moment, due.set_result, None)
    await due


async def settle():
    for _ in range(60):
        await asyncio.sleep(0)


def ended(task):
    """How a task stands: None while it goes on, "done", "cancelled" or the name of the error."""
    if not task.done():
        return None
    if task.cancelled():
        return "cancelled"
    return type(task.exception()).__name__ if task.exception() else "done"


class HouseGame:
    def __init__(self, script):
        from snowplant.pumphouse import PumpHouse
        self.house = PumpHouse(script["water"], script["air"])
        self.steps, self.tasks, self.grants, self.given, self.closes = script["steps"], {}, {}, set(), {}

    async def ask(self, name, water, air, urgent, patience, giver=None):
        if giver is not None:
            self.give(giver)
        self.grants[name] = await self.house.draw(name, water, air, urgent=urgent, patience=patience)

    def give(self, name):
        self.grants[name].give_back()
        self.given.add(name)

    def do(self, what, *rest):
        if what == "ask":
            self.tasks[rest[0]] = asyncio.ensure_future(self.ask(*rest))
        elif what == "give and ask":  # one task, with nothing between the two
            self.tasks[rest[1]] = asyncio.ensure_future(self.ask(*rest[1:], giver=rest[0]))
        elif what == "give":
            self.give(rest[0])
        elif what == "cancel":
            self.tasks[rest[0]].cancel()
        elif what == "resize":
            self.house.resize(water=rest[0], air=rest[1])
        elif what == "close":
            self.closes[rest[0]] = asyncio.ensure_future(self.house.close())
        elif what == "cancel close":
            self.closes[rest[0]].cancel()

    def state(self, name):
        if name in self.grants:
            return "given" if name in self.given else "has it"
        return ended(self.tasks[name]) or "waits"

    async def play(self):
        seen = []
        for moment, does in self.steps:
            await until(moment)
            for what in does:
                if what[0] in ("give", "give and ask") and what[1] not in self.grants:
                    return seen  # the scenario can't go on, and what was seen before says why
                self.do(*what)
            await settle()
            seen.append({"out": list(self.house.in_use), "line": list(self.house.waiting),
                         "states": {name: self.state(name) for name in self.tasks},
                         "closes": {name: ended(task) for name, task in self.closes.items()}})
        return seen


class Valve:
    def __init__(self, diary, gun):
        self.diary, self.name, self.opens, self.shuts, self.fails = diary, gun["name"], gun["opens"], gun["shuts"], gun["fails"]
        self.water, self.air, self.flows, self.runs = gun["water"], gun["air"], False, 0

    def note(self, what):
        self.diary.append([self.name, what, round(asyncio.get_running_loop().time(), 3)])

    async def open(self):
        from snowplant.errors import ValveError
        self.note("opens")
        self.runs, self.flows = self.runs + 1, True
        await asyncio.sleep(self.opens)
        if self.fails.get(str(self.runs)) == "open":
            raise ValveError("doesn't open")

    async def shut(self):
        from snowplant.errors import ValveError
        self.note("shuts")
        try:
            await asyncio.sleep(self.shuts)
        except asyncio.CancelledError:
            self.note("left half open")
            raise
        self.flows = False
        self.note("shut")
        if self.fails.get(str(self.runs)) == "shut":
            raise ValveError("only the spring shut it")


class GunGame:
    """Runs of guns that are started and stopped one by one, or a Night when the script has one."""

    def __init__(self, script):
        from snowplant.gun import Gun
        from snowplant.night import Night, Run
        from snowplant.pumphouse import PumpHouse
        self.house, self.diary = PumpHouse(script["water"], script["air"]), []
        self.valves = [Valve(self.diary, gun) for gun in script["guns"]]
        guns = [Gun(gun["name"], self.house, valve, gun["water"], gun["air"], urgent=gun["urgent"])
                for gun, valve in zip(script["guns"], self.valves)]
        self.guns = {gun["name"]: one for gun, one in zip(script["guns"], guns)}
        self.night = Night(self.house, guns, [Run(*run) for run in script["night"]]) if "night" in script else None
        self.steps, self.tasks, self.ends, self.after = script["steps"], {}, {}, None

    def begin(self, name, coroutine):
        task = self.tasks[name] = asyncio.ensure_future(coroutine)
        loop = asyncio.get_running_loop()
        task.add_done_callback(lambda _: self.ends.__setitem__(name, round(loop.time(), 3)))

    def do(self, what, *rest):
        if what == "run":
            self.begin(rest[0], self.guns[rest[1]].run(rest[2]))
        elif what == "stop":
            self.tasks[rest[0]].cancel()
        elif what == "resize":
            self.house.resize(water=rest[0], air=rest[1])
        elif what == "night":
            self.begin("night", self.night.run())
        elif what == "stop night":
            self.begin(rest[0], self.night.stop())

    async def play(self):
        flows = []
        for moment, does in self.steps:
            await until(moment)
            for what in does:
                self.do(*what)
            await settle()
            flows.append([list(self.house.in_use), [sum(v.water for v in self.valves if v.flows), sum(v.air for v in self.valves if v.flows)]])
        outcomes = {name: ended(task) or "never ends" for name, task in self.tasks.items()}
        night = self.tasks.get("night")
        if night and outcomes["night"] == "done":
            outcomes["night"] = night.result()
        return {"diary": self.diary, "flows": flows, "outcomes": outcomes, "ends": self.ends}


def play(game, script):
    loop = Loop()
    asyncio.set_event_loop(loop)

    async def whole():
        return await game(script).play()

    try:
        return loop.run_until_complete(whole())
    except Exception as error:
        return {"error": f"{type(error).__name__}: {error}"[:200]}
    finally:
        for task in asyncio.all_tasks(loop):
            task._log_destroy_pending = False
        asyncio.set_event_loop(None)


todo = json.load(sys.stdin)
print("\n" + json.dumps({"house": [play(HouseGame, script) for script in todo["house"]],
                         "guns": [play(GunGame, script) for script in todo["guns"]]}), flush=True)
