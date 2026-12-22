"""The state-file lock."""
from __future__ import annotations

import contextlib
import errno
import importlib
import json
import os
import subprocess
import sys
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from support import SCRIPTS, SLOWDOWN, Sandbox, calls, fallback, gates, held, hooks, report, run_cli, settings, spawn, store
from modelrouter import edit_record

_HOLD = ("import sys; sys.path.insert(0, sys.argv[1])\n"
         "from modelrouter import store\n"
         "with store.locked(store.data_dir() / sys.argv[2]):\n"
         "    print('ready', flush=True)\n"
         "    sys.stdin.readline()\n")


@contextlib.contextmanager
def held_elsewhere(name: str):
    """Another process holds this state file's lock until a line reaches its stdin, it is killed, or the block ends."""
    holder = subprocess.Popen([sys.executable, "-c", _HOLD, str(SCRIPTS), name], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, encoding="utf-8", env={**os.environ})
    try:
        if holder.stdout.readline().strip() != "ready":
            raise AssertionError("the holder did not take the lock")
        yield holder
    finally:
        holder.kill()
        holder.wait(timeout=60)
        holder.stdin.close()
        holder.stdout.close()


def let_go(holder: subprocess.Popen) -> None:
    holder.stdin.write("go\n")
    holder.stdin.flush()


@contextlib.contextmanager
def past_the_short_wait(action, after=None):
    """Run `action` once a lock wait has slept for LOCK_WAIT_SECONDS; `after` counts the sleeps that follow it."""
    started: list = []

    def sleep(seconds: float) -> None:
        if not started:
            started.append(time.monotonic())
        elif len(started) == 1 and time.monotonic() - started[0] >= store.LOCK_WAIT_SECONDS:
            started.append(True)
            action()
        elif after is not None:
            after.append(seconds)
        time.sleep(seconds)

    clock = types.SimpleNamespace(time=time.time, monotonic=time.monotonic, monotonic_ns=time.monotonic_ns, sleep=sleep)
    with mock.patch.object(store, "time", clock):
        yield
    if len(started) < 2:
        raise AssertionError("the write never waited past the short wait")


class DataFolderThatCannotBeMade(Sandbox):
    def test_a_data_path_under_a_file_still_routes_and_no_hook_fails(self):
        blocker = Path(self.tmp.name) / "a-file"
        blocker.write_text("")
        os.environ["CLAUDE_PLUGIN_DATA"] = str(blocker / "sub")
        hook_input = self.call("general-purpose", "Find where X is defined")
        code, out = run_cli("pre-agent", hook_input)
        self.assertEqual((code, json.loads(out)["hookSpecificOutput"]["updatedInput"]["model"]), (0, "sonnet"))
        for name in ("session-start", "mod-end", "post-agent", "stop"):
            self.assertEqual(run_cli(name, hook_input)[0], 0, name)

    def test_a_lock_that_cannot_be_opened_lets_a_change_go_unsaved_and_an_error_under_the_lock_still_raises(self):
        blocker = Path(self.tmp.name) / "a-file"
        blocker.write_text("")
        changes = []
        data, status = store.try_update(blocker / "sub" / "state.json", lambda data: changes.append(data.update(a=1)))
        self.assertEqual((data, status, len(changes)), ({"a": 1}, "unreadable", 1))
        with mock.patch.object(store, "locked", side_effect=PermissionError(errno.EACCES, "denied")):
            self.assertEqual(store.try_update(self.data / "state.json", lambda data: data.update(a=1)), ({"a": 1}, "unreadable"))
        self.assertFalse((self.data / "state.json").exists())

        def fails(data: dict) -> None:
            raise PermissionError(errno.EACCES, "denied")
        with self.assertRaises(PermissionError):
            store.try_update(self.data / "state.json", fails)


class WhenTheDiskIsFull(Sandbox):
    """A hook that saves state on the side still does its job; a command whose job is the save says it didn't."""

    def full(self):
        return mock.patch.object(store, "write_atomic", side_effect=OSError(errno.ENOSPC, "No space left on device"))

    def test_hooks_that_save_on_the_side_still_answer(self):
        for name, hook_input, answer in (
                ("session-start", {"session_id": "s1", "model": "claude-sonnet-5-5", "source": "startup"}, None),
                ("mod-start", {"session_id": "s1", "settings": {"user": {"availableModels": ["haiku"]}}}, "delegate"),
                ("model-switch", {"session_id": "s1", "to_model": "claude-opus-5-5"}, None),
                ("mod-check", {"session_id": "s1", "model": "claude-haiku-5-5"}, "question"),
                ("mod-status", {"session_id": "s1", "setup": {"model": "claude-sonnet-5-5", "effort": "low"}}, "line"),
                ("mod-end", {"session_id": "s1"}, "ok")):
            with self.subTest(hook=name), self.full():
                code, out = run_cli(name, hook_input)
                self.assertEqual(code, 0)
                self.assertTrue(answer is None and not out or answer in json.loads(out))

    def transcript(self, name: str, command: str) -> str:
        path = Path(self.tmp.name) / name
        path.write_text(json.dumps({"timestamp": "2099-01-01T00:00:00Z", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": command}}]}}) + "\n")
        return str(path)

    def edit_checks(self, session: str, disk_full: bool) -> list:
        """The edit note, the hand-back note, the agent's stop and the Stop check, each as (name, exit code, output)."""
        agent = {"session_id": session + "a", "agent_id": "a1", "agent_type": "model-router:implementer"}
        self.options(verify_gate="true")
        for hook_input in (agent, {"session_id": session + "b", "agent_id": "a2"}):  # the edits that landed before the disk filled
            hooks.post_edit({**hook_input, "tool_input": {"file_path": "pages.py"}})
        shell = {"agent_transcript_path": self.transcript(f"{session}-agent.jsonl", "cat pages.py")}
        main = {"transcript_path": self.transcript(f"{session}-main.jsonl", "ls")}
        calls = (("post-edit", {**agent, "tool_input": {"file_path": "pages.py"}}),
                 ("handing-back", {**agent, **shell, **main}),
                 ("agent-stopped", {**agent, **shell, "last_assistant_message": "Fixed."}),
                 ("stop", {"session_id": session + "a", **main}), ("stop", {"session_id": session + "b", **main}))
        with self.full() if disk_full else contextlib.nullcontext():
            return [(name, *run_cli(name, hook_input)) for name, hook_input in calls]

    def test_the_edit_note_the_hand_back_the_agents_stop_and_the_stop_check_still_answer(self):
        normal = self.edit_checks("n", disk_full=False)
        self.assertIn("model-router:", normal[-1][2])
        found = self.edit_checks("f", disk_full=True)
        self.assertEqual([(name, code) for name, code, _ in found], [(name, 0) for name, _, _ in normal])
        self.assertEqual([out for _, _, out in found], [out for _, _, out in normal])

    def test_a_routing_switch_that_cannot_be_saved_says_so(self):
        with self.full():
            code, out = run_cli("mod-status", {"session_id": "s1", "routing": "off"})
        answer = json.loads(out)
        self.assertEqual((code, answer["routing"], answer["reply"]), (0, True, "Routing stays on: the switch could not be saved."))

    def test_forgetting_the_learned_availability_says_it_was_left_as_is(self):
        store.update_state(lambda state: state.update(health={"haiku": {"fail": 1}}))
        with self.full():
            self.assertIn("left as is", self.out("models", "--reset"))


class WhoHoldsTheLock(Sandbox):
    def test_a_hook_names_its_session_as_the_owner_of_the_locks_it_takes(self):
        run_cli("stop", {"session_id": "s1", "cwd": str(self.project)})
        self.assertEqual(store.owner, "s1")

    def test_waiting_on_the_sessions_own_lock_is_not_another_sessions(self):
        path = store.data_dir() / "sample.json"
        store.owner = "s1"
        with held(path, "s1"), mock.patch.object(store, "LOCK_WAIT_SECONDS", 0.05):
            self.assertEqual(store.try_update(path, lambda data: data.update(b=2))[1], "busy")
        counts = store.lock_counts()["sample.json"]
        self.assertEqual((counts["skipped"], counts.get("other_session")), (1, None))


class LedgerAge(Sandbox):
    def test_a_row_whose_time_has_no_zone_is_read_as_utc_and_trimmed_when_old(self):
        store.ledger_path().write_text(json.dumps({"ts": "2020-01-01T00:00:00", "event": "old"}) + "\n")
        store.append_ledger({"event": "new"})
        self.assertEqual([row["event"] for row in (json.loads(line) for line in store.ledger_path().read_text().splitlines())],
                         ["new"])


class StoreLock(Sandbox):
    def test_lock_counts_that_no_longer_parse_start_over(self):
        self.data.mkdir(exist_ok=True)
        (self.data / "locks.json").write_text("{half a file")
        store._count(self.data / "state.json", "waits")
        self.assertEqual(store.lock_counts()["state.json"]["waits"], 1)

    def test_a_lock_count_that_is_infinite_or_junk_starts_over(self):
        self.data.mkdir(exist_ok=True)
        (self.data / "locks.json").write_text('{"state.json":{"waits":1e400,"skipped":"x"},"schema":1}')
        store._count(self.data / "state.json", "waits", "skipped")
        counts = store.lock_counts()["state.json"]
        self.assertEqual((counts["waits"], counts["skipped"]), (1, 1))

    def test_a_write_that_fails_leaves_no_temp_file_behind(self):
        self.data.mkdir(exist_ok=True)
        path = self.data / "sample.json"

        class Full:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def write(self, text):
                raise OSError(28, "No space left on device")

        def private_file(tmp, flags, newline=None):
            tmp.touch()
            return Full()

        with mock.patch.object(store, "_private_file", private_file), self.assertRaises(OSError):
            store.write_atomic(path, "{}")
        self.assertEqual(list(self.data.glob("*.tmp")), [])

    def test_two_waiters_on_a_lock_left_by_a_dead_hook_never_both_hold_it(self):
        self.data.mkdir(exist_ok=True)
        path = self.data / "sample.json"
        store.write_atomic(path, json.dumps({"n": 0}))
        lock = self.data / "sample.json.flock"
        lock.write_text("dead")
        os.utime(lock, (time.time() - 60, time.time() - 60))
        b_inside = threading.Event()
        guard = threading.Lock()
        inside = [0]
        most = [0]

        def add(name):
            with store.locked(path):
                with guard:
                    inside[0] += 1
                    most[0] = max(most[0], inside[0])
                n = store.load_state_file(path).get("n", 0)
                if name == "B":
                    b_inside.set()
                    time.sleep(0.3)  # A arrives while B holds the lock and has not written yet
                store.write_atomic(path, json.dumps({"n": n + 1}))
                with guard:
                    inside[0] -= 1

        b = threading.Thread(target=add, args=("B",), name="B")
        with mock.patch.object(store, "LOCK_WAIT_SECONDS", 5 * SLOWDOWN):  # a stalled runner mustn't time A out
            b.start()
            self.assertTrue(b_inside.wait(5 * SLOWDOWN))
            a = threading.Thread(target=add, args=("A",), name="A")
            a.start()
            a.join()
            b.join()
        self.assertEqual(most[0], 1)
        self.assertEqual(store.load_state_file(path).get("n"), 2)

    def test_a_hook_killed_while_holding_a_lock_does_not_skip_the_next_write(self):
        code = ("import sys, time; sys.path.insert(0, sys.argv[1])\n"
                "from modelrouter import store\n"
                "with store.locked(store.data_dir() / 'state.json'):\n"
                "    print('ready', flush=True)\n"
                "    time.sleep(60)\n")
        holder = subprocess.Popen([sys.executable, "-c", code, str(SCRIPTS)], stdout=subprocess.PIPE,
                                  text=True, env={**os.environ})
        self.assertEqual(holder.stdout.readline().strip(), "ready")
        holder.kill()
        holder.wait(timeout=30 * SLOWDOWN)
        holder.stdout.close()
        self.assertEqual(store.try_update(self.data / "state.json", lambda data: data.update(a=1))[1], "saved")
        self.assertEqual(store.load_state_file(self.data / "state.json"), {"a": 1})

    def test_a_lock_let_go_names_no_holder(self):
        self.data.mkdir(exist_ok=True)
        path = self.data / "state.json"
        store.owner = "s1"
        with store.locked(path):
            with open(self.data / "state.json.flock", "rb") as held:
                held.seek(1)  # byte 0 is the locked byte, which Windows lets nobody else read
                self.assertIn(b"s1", held.read())
        self.assertEqual((self.data / "state.json.flock").read_bytes(), b"")

    @unittest.skipIf(os.name == "nt", "flock is POSIX")
    def test_a_filesystem_without_locks_writes_without_one(self):
        # Some NFS, SMB and FUSE mounts can't lock. A lost update there beats losing routing or a second per write.
        self.data.mkdir(exist_ok=True)
        path = self.data / "state.json"
        for code in (errno.ENOLCK, errno.EOPNOTSUPP):
            started = time.monotonic()
            with mock.patch.object(store.fcntl, "flock", side_effect=OSError(code, os.strerror(code))):
                self.assertEqual(store.try_update(path, lambda data: data.update({str(code): 1}))[1], "saved")
            self.assertLess(time.monotonic() - started, store.LOCK_WAIT_SECONDS / 2)
        self.assertEqual({k: v for k, v in store.load_state_file(path).items() if k.isdigit()},
                         {str(errno.ENOLCK): 1, str(errno.EOPNOTSUPP): 1})
        self.assertEqual(store.lock_counts(), {})

    def test_on_windows_a_held_range_is_busy_and_a_filesystem_without_locks_writes_without_one(self):
        # The binding os.name "nt" installs, with a stand-in msvcrt. The CRT's _locking sets EACCES for a range another
        # process holds, and EINVAL where the filesystem can't lock (learn.microsoft.com, _locking).
        self.data.mkdir(exist_ok=True)
        path = self.data / "state.json"
        failure: list = []

        def locking(handle, mode, size):
            if failure and mode == fake.LK_NBLCK:
                raise OSError(failure[0], os.strerror(failure[0]))

        fake = types.SimpleNamespace(LK_NBLCK=2, LK_UNLCK=0, locking=locking)
        try:
            with mock.patch.dict(sys.modules, {"msvcrt": fake}), mock.patch.object(os, "name", "nt"):
                importlib.reload(store)
            self.assertIs(store._HELD, PermissionError)
            with mock.patch.object(store, "LOCK_WAIT_SECONDS", 0.05):
                for code, status in ((None, "saved"), (errno.EINVAL, "saved"), (errno.EACCES, "busy")):
                    failure[:] = [code] if code else []
                    with self.subTest(errno=code):
                        self.assertEqual(store.try_update(path, lambda data: data.update(n=1))[1], status)
        finally:
            importlib.reload(store)
            store.set_clock(lambda: self.clock)


class PatientWrites(Sandbox):
    """A write that undoes a record or sets a switch waits LOCK_RETRY_SECONDS more before it is skipped."""

    def setUp(self):
        super().setUp()
        self.data.mkdir(exist_ok=True)
        self.chosen = (store.LOCK_WAIT_SECONDS, getattr(store, "LOCK_RETRY_SECONDS", None))
        # The holder lets go once the short wait is over, so only the patient wait needs room on a slow machine.
        for name, value in (("LOCK_WAIT_SECONDS", 0.2), ("LOCK_RETRY_SECONDS", 30)):
            patch = mock.patch.object(store, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def entry(self, name: str, key: str) -> dict:
        found = store.load_entry(name, key)
        found.pop("_at", None)
        return found

    def test_a_patient_write_lands_after_the_short_wait_and_a_plain_one_is_skipped(self):
        with held_elsewhere("sample.json") as holder:
            self.assertEqual(store.mutate_entry("sample", "s1", lambda entry: entry.update(plain=1)), "busy")
            with past_the_short_wait(lambda: let_go(holder)):
                self.assertEqual(store.mutate_entry("sample", "s1", lambda entry: entry.update(patient=1), patient=True), "saved")
        self.assertEqual(self.entry("sample", "s1"), {"patient": 1})
        self.assertEqual((store.lock_counts()["sample.json"]["skipped"], store.lock_counts()["sample.json"]["waits"]), (1, 1))

    def test_a_holder_that_dies_during_the_wait_frees_a_patient_write_at_its_next_try(self):
        def kill():
            holder.kill()
            holder.wait(timeout=60)

        sleeps: list = []
        with held_elsewhere("sample.json") as holder, past_the_short_wait(kill, after=sleeps):
            self.assertEqual(store.mutate_entry("sample", "s1", lambda entry: entry.update(n=1), patient=True), "saved")
        # Windows may free a dead process's lock a little later; anything short of the 30 s retry shows it was not waited out.
        self.assertLess(sum(sleeps), store.LOCK_RETRY_SECONDS / 2, "the write waited behind a dead holder")

    def test_a_holder_that_never_lets_go_skips_the_patient_write_after_its_retry_and_counts_it_once(self):
        store.save_entry("sample", "s1", {"n": 1})
        changed = []
        with held(self.data / "sample.json"), mock.patch.object(store, "LOCK_WAIT_SECONDS", 0.05), \
                mock.patch.object(store, "LOCK_RETRY_SECONDS", 0.1):
            self.assertEqual(store.mutate_entry("sample", "s1", lambda entry: changed.append(entry.update(n=2)), patient=True), "busy")
        self.assertEqual((len(changed), self.entry("sample", "s1")), (1, {"n": 1}))
        counts = store.lock_counts()["sample.json"]
        self.assertEqual((counts.get("skipped"), counts.get("waits")), (1, None))
        with mock.patch.object(store, "LOCK_WAIT_SECONDS", 1.0), mock.patch.object(store, "LOCK_RETRY_SECONDS", 1.0):
            self.assertIn("(1 s, or 2 s for a write that clears", "\n".join(report.lock_table(report.lock_rows())))

    def test_the_lock_note_names_every_kind_of_patient_write(self):
        note = report.lock_table([{"file": "switches.json", "waits": 1, "other_session": 0, "skipped": 1}])[-1]
        for kind in ("waiting rewrite", "background agent's launch", "routing switch", "model a person's prompt asks for",
                     "agent folders"):
            self.assertIn(kind, note)

    def test_the_longest_wait_is_the_short_wait_plus_the_retry(self):
        clock = [0.0]

        def sleep(seconds: float) -> None:
            clock[0] += seconds

        fake = types.SimpleNamespace(time=time.time, monotonic=lambda: clock[0], monotonic_ns=time.monotonic_ns, sleep=sleep)
        short, retry = self.chosen
        self.assertEqual((short, retry), (1.0, 1.0))  # the hook budgets in docs/ARCHITECTURE.md assume these
        waited = {}
        with mock.patch.object(store, "LOCK_WAIT_SECONDS", short), mock.patch.object(store, "LOCK_RETRY_SECONDS", retry), \
                held(self.data / "sample.json"), mock.patch.object(store, "time", fake):
            for patient in (False, True):
                clock[0] = 0.0
                self.assertEqual(store.mutate_entry("sample", "s1", lambda entry: None, patient=patient), "busy")
                waited[patient] = clock[0]
        self.assertTrue(short <= waited[False] <= short + store.LOCK_POLL_MAX, waited)
        self.assertTrue(short + retry <= waited[True] <= short + retry + store.LOCK_POLL_MAX, waited)

    def test_a_result_clears_the_pending_rewrite_once_the_holder_lets_go(self):
        fallback.remember("s1", "call", {"model": "haiku", "was": "opus"})
        with held_elsewhere("pending.json") as holder, past_the_short_wait(lambda: let_go(holder)):
            fallback.forget("s1", "call")
        self.advance(fallback.REFUSED_AFTER + 1)
        self.assertEqual((self.entry("pending", "s1"), fallback.refused("s1", "call")), ({}, None))

    def test_an_agent_stopping_clears_its_launch_record_so_its_work_is_still_called_unchecked(self):
        calls._mutate("launched", "s1", lambda waiting: store.keep(waiting, "agent-1", {"level": "standard", "task": "t"}))
        edit_record.note_tool_edit("s1", True, [])
        with held_elsewhere("launched.json") as holder, past_the_short_wait(lambda: let_go(holder)):
            calls.returned("s1", calls.Outcome("stop", agent_id="agent-1"))
        self.assertEqual(self.entry("launched", "s1"), {})
        self.assertEqual(gates.unchecked_at_return("s1"), gates._EARLY)

    def test_a_model_the_prompt_asks_for_while_the_lock_is_held_still_lifts_the_bound(self):
        with held_elsewhere(settings.SWITCHES + ".json") as holder, past_the_short_wait(lambda: let_go(holder)):
            spawn.named(settings.Snapshot({"session_id": "s1"}), "use opus")
        self.assertEqual(self.entry(settings.SWITCHES, "s1")["named"], "opus")

    def test_a_routing_switch_set_while_the_lock_is_held_sticks(self):
        with held_elsewhere(settings.SWITCHES + ".json") as holder, past_the_short_wait(lambda: let_go(holder)):
            code, out = run_cli("mod-status", {"session_id": "s1", "routing": "off"})
        self.assertEqual((code, json.loads(out)["routing"]), (0, False))
        self.assertEqual(settings.resolve(session_id="s1").mode, "off")


class HookBudgets(unittest.TestCase):
    """Each settings hook counted here declares a timeout above its worst case with every lock contended."""

    # Per hook: patient writes, other locked writes, file scans (each up to gates._SCAN_SECONDS), counted along every
    # path the hook can take. A lock added on one of these paths must be added here.
    COUNTED = {"post-agent": (1, 8, 0), "agent-failed": (1, 2, 0), "agent-stopped": (1, 5, 2), "user-prompt": (1, 3, 0),
               "session-start": (1, 2, 0), "model-switch": (0, 2, 0)}
    START = 0.5  # Python start, imports and reading the transcript tail
    MARGIN = 2.0

    def test_the_architecture_page_names_each_hook_timeout_that_is_not_ten_seconds(self):
        groups = json.loads((SCRIPTS.parent / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        page = (SCRIPTS.parents[2] / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        sentence = next(line for line in page.splitlines() if line.startswith("A mod round trip times out")).split(". ")[0]
        self.assertIn("a settings hook after 10", sentence)
        for event, group in groups.items():
            for timeout in {h["timeout"] for g in group for h in g["hooks"]} - {10}:
                with self.subTest(event=event, timeout=timeout):
                    self.assertRegex(sentence, rf"`{event}`[^()]*?after {timeout}\b")

    def test_each_hook_with_a_patient_write_has_room_for_its_worst_case(self):
        groups = json.loads((SCRIPTS.parent / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        declared = {h["args"][-1]: h["timeout"] for event in groups.values() for group in event for h in group["hooks"]}
        for hook, (patient, plain, scans) in self.COUNTED.items():
            worst = (self.START + patient * (store.LOCK_WAIT_SECONDS + store.LOCK_RETRY_SECONDS)
                     + plain * store.LOCK_WAIT_SECONDS + scans * gates._SCAN_SECONDS)
            with self.subTest(hook=hook, worst=worst):
                self.assertGreaterEqual(declared[hook], worst + self.MARGIN)

    def test_the_architecture_page_gives_each_hook_its_counted_worst_case(self):
        page = (SCRIPTS.parents[2] / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
        for hook, (patient, plain, scans) in self.COUNTED.items():
            worst = (self.START + patient * (store.LOCK_WAIT_SECONDS + store.LOCK_RETRY_SECONDS)
                     + plain * store.LOCK_WAIT_SECONDS + scans * gates._SCAN_SECONDS)
            with self.subTest(hook=hook, worst=worst):
                self.assertRegex(page, rf"`{hook}`(?: takes)? about {worst:g} ")


class ClaudeHomeWhenHooksLoseTheConfigFolder(Sandbox):
    """With CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1 a hook has no CLAUDE_CONFIG_DIR but keeps CLAUDE_PLUGIN_DATA."""

    def home_for(self, config, data):
        with mock.patch.dict(os.environ):
            for name, value in (("CLAUDE_CONFIG_DIR", config), ("CLAUDE_PLUGIN_DATA", data)):
                os.environ.pop(name, None)
                if value is not None:
                    os.environ[name] = value
            return store.claude_home()

    def test_the_config_folder_wins_over_the_data_path(self):
        cfg = Path(self.tmp.name) / "cfg"
        self.assertEqual(self.home_for(str(cfg), str(cfg / "plugins" / "data" / "model-router")), cfg)

    def test_the_folder_above_plugins_is_read_from_the_data_path(self):
        cfg = Path(self.tmp.name) / "cfg"
        self.assertEqual(self.home_for(None, str(cfg / "plugins" / "data" / "model-router")), cfg)

    def test_another_data_path_shape_falls_back_to_the_default(self):
        base = Path(self.tmp.name)
        for data in (base / "elsewhere" / "model-router", base / "cfg" / "x" / "data" / "model-router"):
            with self.subTest(data=str(data)):
                self.assertEqual(self.home_for(None, str(data)), Path.home() / ".claude")

    def test_no_folder_set_falls_back_to_the_default(self):
        self.assertEqual(self.home_for(None, None), Path.home() / ".claude")

    def test_an_empty_config_folder_counts_as_unset(self):
        cfg = Path(self.tmp.name) / "cfg"
        self.assertEqual(self.home_for("", str(cfg / "plugins" / "data" / "model-router")), cfg)
        self.assertEqual(self.home_for("", None), Path.home() / ".claude")


class TheSandboxItself(unittest.TestCase):
    """A sandboxed test reads none of the caller's Claude settings and leaves nothing in the user's real folders."""

    def test_no_claude_anthropic_aws_or_eval_variable_of_the_caller_reaches_it(self):
        ours = ("CLAUDE_", "ANTHROPIC_", "AWS_", "EVAL_MODEL_ROUTER_")
        outside = {"CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST": "1", "CLAUDE_CODE_SOMETHING_NEW": "1",
                   "ANTHROPIC_MODEL": "x", "AWS_PROFILE": "x", "EVAL_MODEL_ROUTER_DELEGATION": "off"}
        with mock.patch.dict(os.environ, outside):
            box = Sandbox()
            box.setUp()
            try:
                seen = {n for n in os.environ if n.startswith(ours)}
            finally:
                box.tearDown()
                box.doCleanups()
            self.assertEqual(seen, set(box.env))

    @unittest.skipIf(sys.platform == "win32", "the launcher keeps no bytecode of its own on Windows")
    def test_bytecode_a_launcher_run_left_for_its_folder_is_removed(self):
        import pwd
        import shutil
        box = Sandbox()
        box.setUp()
        folder = Path(box.tmp.name).resolve()
        mirror = Path(pwd.getpwuid(os.getuid()).pw_dir, ".cache", "model-router", "pycache", *folder.parts[1:])
        self.addCleanup(shutil.rmtree, mirror, True)
        launcher = Path(box.tmp.name) / "plugin" / "scripts"
        shutil.copytree(SCRIPTS, launcher, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        # -B: the launcher keeps its bytecode in the real home only when Python is told not to write it.
        subprocess.run([sys.executable, "-B", str(launcher / "model-router.py"), "usage"], env=os.environ.copy(),
                       capture_output=True, timeout=60 * SLOWDOWN, check=True)
        self.assertTrue(any(mirror.rglob("*.pyc")), "the launcher kept no bytecode, so there is nothing to remove")
        box.tearDown()
        box.doCleanups()
        self.assertFalse(mirror.exists())

if __name__ == "__main__":
    unittest.main()
