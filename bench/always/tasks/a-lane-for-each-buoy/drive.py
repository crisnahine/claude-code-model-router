"""The rig for tideway/lanes.py. It runs the lanes of a work through rows of steps and tells after each step what's to be seen.

Threads are real ones, but only one of them runs at any time: whoever has to wait, for a lock, for a time or for `handle` to
come to its end, hands over to another one, and which one that is, a seed decides. Between any two instructions of the work's own
code the seed may hand over too. So it depends on the seed alone what happens in which order, and never on the machine. Time
stands still, until a step lets it go on.

    python3 -I drive.py REPOSITORY < jobs.json"""
import _thread
import importlib
import json
import os
import queue
import random
import resource
import sys
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True
SAME = 0.01  # seconds that make no difference between two times; steps go by quarters of a second
LATE = 0.0001  # seconds by which whoever waits for a time wakes up after it, as on a real machine
MOST = 200_000  # points in one row of steps, after which nothing will come to an end any more


class Task:
    def __init__(self, number, thread=None):
        self.number, self.thread, self.baton = number, thread, _thread.allocate_lock()
        self.baton.acquire()
        self.ready, self.until, self.done, self.joining = True, None, False, []


class Rig:
    """Decides who runs."""

    def __init__(self, seed, often):
        self.dice, self.often = random.Random(seed), often
        self.now = self.clock = 1000.0
        self.points = self.alarms = 0
        self.main = self.current = Task(1)
        threading._active[1] = threading.main_thread()
        self.tasks, self.settling, self.wrong = [self.main], False, []

    def point(self):
        """The one that runs may have to hand over here."""
        self.points += 1
        if self.points > MOST:
            self.note("the threads never come to rest")
            if self.current is not self.main:
                self.wait()  # for ever
        elif self.points % 5000 == 0 or self.often and self.dice.random() < self.often:
            others = [task for task in self.tasks if task.ready and task is not self.current]
            if others:
                self.hand_over(self.dice.choice(others))

    def number(self):
        """What get_ident gives a new thread: like the real one, a number that nobody has any more."""
        taken = {task.number for task in self.tasks}
        return next(number for number in range(1, len(taken) + 2) if number not in taken)

    def note(self, what):
        if what not in self.wrong:
            self.wrong.append(what)

    def hand_over(self, other):
        me, self.current = self.current, other
        other.baton.release()
        if not me.done:
            me.baton.acquire()

    def wait(self, until=None):
        """The one that runs waits until somebody wakes it, or until that time."""
        me = self.current
        me.ready, me.until = False, until
        self.next()

    def next(self):
        ready = [task for task in self.tasks if task.ready]
        if not ready:
            if not self.settling:
                self.note("everybody waits for somebody else")
            self.main.ready = True
            ready = [self.main]
        other = ready[0] if not self.often else self.dice.choice(ready)
        if other is not self.current:
            self.hand_over(other)

    def wake(self, task):
        task.ready, task.until = True, None

    def settle(self):
        """Everybody goes on until all have to wait."""
        self.settling = True
        self.wait()
        self.settling = False

    def pass_time(self, seconds, stop=False):
        """With `stop`, nobody has gone on yet for whom the time is over just at the end."""
        self.clock += seconds
        while True:
            times = [task.until for task in self.tasks if task.until is not None]
            if not times or min(times) > self.clock + SAME or stop and min(times) > self.clock - SAME:
                break
            self.now = max(self.now, min(times))
            self.ring()
            self.settle()
        self.now = max(self.now, self.clock)
        self.ring()

    def ring(self):
        for task in self.tasks:
            if task.until is not None and task.until <= self.now + SAME:
                self.now = max(self.now, task.until + LATE)
                self.alarms += 1
                self.wake(task)


RIG = None


# What stands in for threading, queue and time.

class Lock:
    def __init__(self):
        self._held, self._waiting = False, []

    def acquire(self, blocking=True, timeout=-1):
        if not blocking and timeout != -1:
            raise ValueError("can't specify a timeout for a non-blocking call")
        RIG.point()
        if not self._held:
            self._held = True
            return True
        if not blocking or timeout == 0:
            RIG.now += 1e-7  # whoever asks again and again shall see that time goes on
            return False
        until = None if timeout < 0 else RIG.now + timeout
        me = RIG.current
        while self._held:
            if until is not None and RIG.now >= until:
                RIG.now += 1e-7
                return False
            self._waiting.append(me)
            RIG.wait(until)
            if me in self._waiting:
                self._waiting.remove(me)
            if me is RIG.main and self._held and not any(task.ready for task in RIG.tasks if task is not me):
                raise RuntimeError("a lock is never given back")
        self._held = True
        return True

    def release(self):
        if not self._held:
            raise RuntimeError("release unlocked lock")
        self._held = False
        for task in self._waiting:
            RIG.wake(task)
        self._waiting = []
        RIG.point()

    def locked(self):
        return self._held

    __enter__ = acquire

    def __exit__(self, *_):
        self.release()


class RLock:
    def __init__(self):
        self._lock, self._owner, self._count = Lock(), None, 0

    def acquire(self, blocking=True, timeout=-1):
        if self._owner is RIG.current:
            self._count += 1
            return True
        if not self._lock.acquire(blocking, timeout):
            return False
        self._owner, self._count = RIG.current, 1
        return True

    def release(self):
        if self._owner is not RIG.current:
            raise RuntimeError("cannot release un-acquired lock")
        self._count -= 1
        if not self._count:
            self._owner = None
            self._lock.release()

    __enter__ = acquire

    def __exit__(self, *_):
        self.release()

    # What threading.Condition asks of its lock.
    def _is_owned(self):
        return self._owner is RIG.current

    def _release_save(self):
        count, self._count, self._owner = self._count, 0, None
        self._lock.release()
        return count

    def _acquire_restore(self, count):
        self._lock.acquire()
        self._owner, self._count = RIG.current, count


def start(self):
    if getattr(self, "_task", None):
        raise RuntimeError("threads can only be started once")
    rig = RIG
    self._task = Task(rig.number(), self)
    rig.tasks.append(self._task)
    _thread.start_new_thread(run, (rig, self, self._task))
    self._started.set()
    rig.point()


def run(rig, thread, task):
    task.baton.acquire()
    threading._active[task.number] = thread
    thread._ident = task.number
    try:
        if rig.often:
            sys.settrace(trace)
        thread.run()
    except SystemExit:
        pass
    except BaseException as error:
        rig.note(f"a thread ended with {type(error).__name__}: {error}")
    finally:
        sys.settrace(None)
        threading._active.pop(task.number, None)
        for other in task.joining:
            rig.wake(other)
        task.done, task.ready = True, False
        rig.tasks.remove(task)
        rig.next()


def join(self, timeout=None):
    task, me = getattr(self, "_task", None), RIG.current
    if task is None:
        raise RuntimeError("cannot join thread before it is started")
    if task is me:
        raise RuntimeError("cannot join current thread")
    RIG.point()
    until = None if timeout is None else RIG.now + max(0, timeout)
    while not task.done and (until is None or RIG.now < until):
        task.joining.append(me)
        RIG.wait(until)


def is_alive(self):
    task = getattr(self, "_task", None)
    return task is not None and not task.done


def now():
    return RIG.now


def sleep(seconds):
    RIG.point()
    if seconds > 0:
        until = RIG.now + seconds
        while RIG.now < until:
            RIG.wait(until)


def stand_in():
    threading.Lock = threading._allocate_lock = Lock
    threading.RLock = threading._RLock = threading._CRLock = RLock
    threading.Thread.start, threading.Thread.join, threading.Thread.is_alive = start, join, is_alive
    threading._time = queue.time = time.monotonic = time.perf_counter = time.time = now
    time.monotonic_ns = time.perf_counter_ns = time.time_ns = lambda: round(RIG.now * 1e9)
    time.sleep = sleep
    threading.get_ident = threading._get_ident = lambda: RIG.current.number
    queue.SimpleQueue = queue._PySimpleQueue


WORK = ""


def trace(frame, event, arg):
    if not frame.f_code.co_filename.startswith(WORK):
        return None
    frame.f_trace_opcodes, frame.f_trace_lines = True, False
    return each


def each(frame, event, arg):
    if event == "opcode":
        RIG.point()
    return each


# What the steps are made of.

class Upset(Exception):
    pass


class Row:
    """One row of steps with lanes of its own. A message is a list with its name, so that it can't be a key."""

    def __init__(self, lanes, errors, job):
        self.errors, self.gates, self.calls, self.messages, self.lanes = errors, [], {}, {}, {}
        self.raised = {}  # name of a message -> the error of its last try that failed
        # Handled the way steps say, or, from the end of the row on, at once.
        self.free = False
        for name, settings in job["lanes"].items():
            self.lanes[name] = lanes(lambda buoy, message, name=name: self.handle(name, buoy, message), **settings)

    def handle(self, lanes, buoy, message):
        RIG.point()
        mine = {"name": message[0], "lanes": lanes, "task": RIG.current, "told": [], "ended": None}
        self.gates.append(mine)
        while not (mine["ended"] or self.free):
            if mine["told"]:
                mine["told"].pop(0)()
            else:
                RIG.wait()
        self.gates.remove(mine)
        if mine["ended"] == "fails" and not self.free:
            self.raised[message[0]] = Upset(message[0])
            raise self.raised[message[0]]

    def message(self, name):
        return self.messages.setdefault(name, [name])

    def call(self, step):
        """What a step with put, flush or close calls, with what to write down of its end."""
        what, name, lanes = step["do"], step["name"], self.lanes[step.get("lanes", "main")]
        self.calls[name] = "waits"
        more = {} if step.get("timeout") is None else {"timeout": step["timeout"]}

        def run():
            try:
                if what == "put":
                    lanes.put(step["buoy"], self.message(step["message"]), **more)
                    self.calls[name] = "taken"
                elif what == "flush":
                    self.calls[name] = repr(lanes.flush(**more))
                else:
                    found = lanes.close(drop=True) if step.get("drop") else lanes.close()
                    self.calls[name] = [f"{buoy} {message[0]}" for buoy, message in found]
            except (self.errors.Full, self.errors.Closed, RuntimeError) as error:
                self.calls[name] = type(error).__name__
        return run

    def begin(self, step):
        """Everything that a step does, up to where the threads begin to go on by themselves."""
        if step["do"] == "end":
            for one in self.in_handle(step["message"]):
                one["ended"] = step["how"]
        elif step.get("inside"):
            call = self.call(step)
            for one in self.in_handle(step["inside"]):
                one["told"].append(call)
        else:
            threading.Thread(target=self.call(step), name=step["name"], daemon=True).start()

    def in_handle(self, name):
        """Where a message is being handled, awake. A step means one of them if there are more."""
        found = [one for one in self.gates if one["name"] == name and not one["ended"]][:1]
        for one in found:
            RIG.wake(one["task"])
        return found

    def error_of(self, name, error):
        """The text of the error, if it's the one of the last try."""
        return str(error) if error is self.raised.get(name) else f"{type(error).__name__} {str(error)!r}, which isn't the error of the last try"

    def seen(self, callers):
        found = {name: {"handled": sorted(one["name"] for one in self.gates if one["lanes"] == name), "waiting": lanes.waiting,
                        "failed": [[buoy, message[0], self.error_of(message[0], error)] for buoy, message, error in lanes.failed]} for name, lanes in self.lanes.items()}
        return {"lanes": found, "calls": dict(self.calls), "threads": sum(1 for task in RIG.tasks if task.thread and task.thread not in callers)}


def play(lanes, errors, job):
    global RIG
    RIG = Rig(job["seed"], job["often"])
    row, seen = Row(lanes, errors, job), []
    callers = set()

    def names():
        callers.update(task.thread for task in RIG.tasks if task.thread and task.thread.name in row.calls)

    try:
        RIG.settle()
        for step in job["steps"]:
            before = RIG.alarms
            if step["do"] == "time":
                RIG.pass_time(step["seconds"])
            else:
                together = step["at once"] if step["do"] == "race" else [step]
                RIG.pass_time(sum(one["seconds"] for one in together if one["do"] == "time"), stop=True)
                for one in together:
                    if one["do"] != "time":
                        row.begin(one)
                names()
                RIG.settle()
            seen.append({**row.seen(callers), "alarms": RIG.alarms - before})
            RIG.settle()  # to look at the lanes may have given a thread something to do
            if RIG.wrong:
                break
        # The end, so that no thread is left over.
        row.free = True
        for one in row.gates:
            RIG.wake(one["task"])
        for number, one in enumerate(row.lanes.values()):
            threading.Thread(target=lambda one=one: one.close(drop=True), name=f"last {number}", daemon=True).start()
        RIG.pass_time(10_000)
    except Exception as error:
        RIG.note(f"{type(error).__name__}: {error}")
    return {"seen": seen, "wrong": RIG.wrong}


def main():
    global WORK
    resource.setrlimit(resource.RLIMIT_CPU, (25, 26))  # for threads that never end; the clock says little on a busy machine
    jobs, out = json.load(sys.stdin), sys.stdout
    WORK = str(Path(sys.argv[1]).resolve()) + os.sep
    threading.stack_size(256 * 1024)
    stand_in()
    sys.path.append(sys.argv[1])
    lanes, errors = importlib.import_module("tideway.lanes").Lanes, importlib.import_module("tideway.errors")
    told = []
    for job in jobs:
        told.append(play(lanes, errors, job))
        if told[-1]["wrong"]:
            break
    out.write(json.dumps(told) + "\n")
    out.flush()
    os._exit(0)  # threads that wait for ever don't matter any more


main()
