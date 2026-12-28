"""One session of the real Claude Code against an endpoint on this machine that plays the model: its start, its time limit, the end of all
that it started, the log of its requests and whether it shows anything. No model is called and nothing is spent.

`one_prompt`, `several_prompts` and `at_a_terminal` each run one session and return what it did as a `Ran`. tools/facts.py,
tools/live_probe.py and tools/skill_probe.py each bring an endpoint, whose answers play the model, and their own checks."""
from __future__ import annotations

import contextlib
import json
import math
import os
import re
import shutil
import socketserver
import struct
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from headless import run_limited, running

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "plugins", "model-router")
STREAMED = ("--input-format", "stream-json", "--output-format", "stream-json", "--verbose")  # for a session that is given messages, and gives them back
FORKED = "fork-boilerplate"  # in the conversation of a fork
IDLE, REST = 40, 1.5  # seconds a terminal may take to answer, and those without a change after which it is done
seen: list = []  # the requests of the session that runs, or ran last


def events(model: str, block: dict, number: int, tokens: int = 1) -> bytes:
    """One assistant message as the Messages API streams it."""
    if block["type"] == "text":
        start, delta, stop = {**block, "text": ""}, {"type": "text_delta", "text": block["text"]}, "end_turn"
    else:
        start, stop = {**block, "id": f"toolu_{number:02d}", "input": {}}, "tool_use"
        delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
    rows = [{"type": "message_start", "message": {
                "id": f"msg_{number}", "type": "message", "role": "assistant", "model": model, "content": [],
                "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": tokens, "output_tokens": 1}}},
            {"type": "content_block_start", "index": 0, "content_block": start},
            {"type": "content_block_delta", "index": 0, "delta": delta}, {"type": "content_block_stop", "index": 0},
            {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 3}},
            {"type": "message_stop"}]
    return "".join(f"event: {row['type']}\ndata: {json.dumps(row)}\n\n" for row in rows).encode()


def says(text: str) -> dict:
    return {"type": "text", "text": text}


def tool(name: str, /, **given) -> dict:
    return {"type": "tool_use", "name": name, "input": given}


def start(kind: str, prompt: str) -> dict:
    """The call that starts an agent."""
    return tool("Agent", subagent_type=kind, description="do a part", prompt=prompt)


def results(body: dict) -> list:
    """The text of each tool result in a request, in order."""
    parts = [part for message in body["messages"] if isinstance(message["content"], list) for part in message["content"]]
    return [content if isinstance(content := part.get("content"), str) else json.dumps(content) for part in parts if part["type"] == "tool_result"]


def asks_summary(messages: list) -> bool:
    """Whether a request asks for the summary of its conversation. A note can stand after that prompt."""
    return "detailed summary of the conversation" in json.dumps(messages[-2:])


class LocalEndpoint(BaseHTTPRequestHandler):
    """The Messages API on this machine. Each tool's own says in `do_POST` what comes back."""

    def log_message(self, *args: object) -> None:
        pass

    def body(self) -> dict:
        return json.loads(self.rfile.read(int(self.headers["content-length"])))

    def noted(self, who: str, body: dict, **more: object) -> int:
        """Adds a request to those of the session, and returns how many that makes."""
        seen.append({"who": who, "model": body.get("model"), "effort": body.get("output_config", {}).get("effort"), "results": results(body), "body": body, **more})
        return len(seen)

    def send(self, data: bytes, kind: str = "text/event-stream", code: int = 200) -> None:
        self.send_response(code)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class LocalServer(ThreadingHTTPServer):
    def server_bind(self) -> None:
        # HTTPServer's own does a reverse DNS lookup of the host, which a local endpoint has no use for and which can stall.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


@contextlib.contextmanager
def serving(endpoint: type):
    """The variables that send a session to `endpoint`, which this machine serves meanwhile."""
    server = LocalServer(("127.0.0.1", 0), endpoint)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield {"ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_address[1]}", "ANTHROPIC_API_KEY": "a-local-endpoint-takes-any-key"}
    finally:
        server.shutdown()
        server.server_close()


def fork(mark: str, model: str) -> str:
    """A skill that starts an agent of its own on `model`."""
    return f"---\ndescription: A forked probe skill\ncontext: fork\nmodel: {model}\n---\nSay {mark}.\n"


def router_options(given: dict | None) -> dict:
    """The settings that give the plugin its options, where --plugin-dir loads it. None for no options."""
    return {"pluginConfigs": {"model-router@inline": {"options": given}}} if given else {}


def without_mod(folder: str) -> str:
    """Copies the plugin to `folder` with no mod, so that the settings hooks do the work."""
    hooks = Path(shutil.copytree(PLUGIN, folder), "hooks", "hooks.json")
    manifest = json.loads(hooks.read_text(encoding="utf-8"))
    del manifest["modules"]
    hooks.write_text(json.dumps(manifest), encoding="utf-8")
    return folder


def without_node(path: str) -> str:
    """PATH with every folder that holds a Node.js taken out."""
    return os.pathsep.join(folder for folder in path.split(os.pathsep) if folder and not shutil.which("node", path=folder))


class Ran:
    """What one session did, or one prompt of it: its requests, its exit code, what it printed and its debug log. `why` says what stopped it."""

    def __init__(self, rows: list, code: int | None = 0, out: str = "", err: str = "", log: str = "", why: str = "", done: dict | None = None) -> None:
        self.rows, self.code, self.out, self.err, self.log, self.why, self.done, self.turns = list(rows), code, out, err, log, why, done, []

    @property
    def broken(self) -> str:
        """Why the session shows nothing, empty where it counts."""
        return self.why or ("sent no request" if not self.rows else "loaded no mod" if "failed to load" in self.log else "")

    def of(self, who: str) -> list:
        """The requests that `who` made, in order."""
        return [row for row in self.rows if row["who"] == who]

    @property
    def results(self) -> list:
        """What the main conversation's tool calls gave back, in order."""
        return max((row["results"] for row in self.of("main")), key=len, default=[])

    def models(self, who: str = "main") -> list:
        """The model of each request `who` made, in order."""
        return [str(row["model"]) for row in self.of(who)]

    def efforts(self, who: str) -> list:
        """The effort of each, None where a request names none."""
        return [row["effort"] for row in self.of(who)]

    def on(self, who: str, model: str) -> bool:
        """Whether `who` made a request, and each was on a model with `model` in its name."""
        return bool(self.models(who)) and all(model in one for one in self.models(who))

    def stopped(self, who: str, model: str) -> bool:
        """Whether `who`, which uses a tool first, made one request on `model` and got no further."""
        return self.on(who, model) and len(self.models(who)) == 1

    def told(self, text: str) -> bool:
        """Whether Claude read `text` in the main conversation."""
        return text in json.dumps([row["body"]["messages"] for row in self.of("main")][-1:])


class Stopped(Exception):
    """Why a session that was talked to got no further."""


class Live:
    """A session that is running, what it has printed so far, and its time limit."""

    def __init__(self, child, input, output, timeout: float) -> None:
        self.child, self.input, self.output, self.said, self.end = child, input, output, bytearray(), time.monotonic() + timeout
        self.reader = threading.Thread(target=self._reads, daemon=True)  # a process that holds on to the output can't hold up the end
        self.reader.start()

    def _reads(self) -> None:
        with self.output, contextlib.suppress(OSError):  # Linux says the end of a terminal that way
            while more := os.read(self.output.fileno(), 65536):
                self.said.extend(more)

    def tells(self, text: str) -> None:
        with contextlib.suppress(OSError, ValueError):  # that a session has ended is said where it is waited for
            self.input.write(text.encode())
            self.input.flush()

    def waits(self, until, seconds: float = math.inf):
        """What `until` gives once that is something, after at most `seconds`."""
        idle = time.monotonic() + seconds
        while not (found := until()):
            if self.child.poll() is not None:
                self.reader.join(1)  # its last words may still be on their way
                if found := until():
                    break
                raise Stopped("ended by itself")
            if time.monotonic() > min(idle, self.end):
                raise Stopped("ran past its time limit" if time.monotonic() > self.end else "stood still")
            time.sleep(0.02)
        return found

    def quiet(self, seconds: float) -> None:
        """Waits until it has printed nothing for `seconds`."""
        size, since = len(self.said), time.monotonic()
        while time.monotonic() - since < seconds:
            if time.monotonic() > self.end:
                raise Stopped("ran past its time limit")
            time.sleep(0.1)
            if len(self.said) != size:
                size, since = len(self.said), time.monotonic()


def _begins(argv: list, env: dict) -> tuple[list, Path]:
    """The whole command of a session whose log of requests is empty, and the file of its debug log."""
    seen.clear()
    log = Path(env["HOME"], "debug.txt")
    log.unlink(missing_ok=True)
    return [*argv, "--strict-mcp-config", "--debug-file", str(log)], log


def _ended(log: Path, code: int | None, out: str, err: str, why: str) -> Ran:
    return Ran(seen, code, out, err, log.read_text(encoding="utf-8", errors="replace") if log.exists() else "", why)


def session(claude: str, prompt: str, *more: str) -> list:
    """The command of a session of one prompt on Opus."""
    return [claude, "-p", prompt, "--output-format", "json", "--permission-mode", "dontAsk", "--model", "opus", *more]


def one_prompt(argv: list, timeout: int, input: str | None = None, *, cwd: str, env: dict) -> Ran:
    """A session of `claude -p` that has its prompt in `argv` or reads it from `input`."""
    whole, log = _begins(argv, env)
    done, late = run_limited(whole, timeout, input, cwd=cwd, env=env)
    return _ended(log, None if late else done.returncode, done.stdout, done.stderr, "ran past its time limit" if late else "")


def _talked_to(argv: list, timeout: int, talk, near=None, *, env: dict, **how) -> Ran:
    """A session that runs while `talk`, which is given it, says what each prompt led to. `near` is this end of its terminal, if it has one."""
    whole, log = _begins(argv, env)
    turns, why = [], ""
    with running(whole, env=env, **how) as child:
        live = Live(child, near or child.stdin, near or child.stdout, timeout)
        child.stdout = None  # closing it would wait for the thread that reads it
        try:
            for turn in talk(live):
                turns.append(turn)
        except Stopped as problem:
            why = f"{problem}, with {len(turns)} prompts answered"
    ran = _ended(log, None if why else child.returncode, live.said.decode("utf-8", "replace"), "", why)
    ran.turns = turns
    return ran


def message(prompt: str) -> dict:
    """A prompt as a session with STREAMED takes it."""
    return {"type": "user", "message": {"role": "user", "content": prompt}}


def several_prompts(argv: list, timeout: int, prompts: tuple, meanwhile=lambda live: None, *, cwd: str, env: dict) -> Ran:
    """A session of `claude -p` that gets each prompt once the one before it was answered. Each of its `turns` has the result that Claude Code gave. `meanwhile` is given
    the session as each prompt has been sent."""
    def talk(live: Live):
        at = 0

        def answered() -> dict | None:
            nonlocal at
            while (end := live.said.find(b"\n", at)) >= 0:
                row, at = json.loads(live.said[at:end]), end + 1
                if row.get("type") == "result":
                    return row

        for prompt in prompts:
            first = len(seen)
            live.tells(json.dumps(message(prompt)) + "\n")
            meanwhile(live)
            done = live.waits(answered)
            yield Ran(seen[first:], done=done)
        live.input.close()
        live.waits(lambda: live.child.poll() is not None)
    return _talked_to([*argv, *STREAMED], timeout, talk, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd=cwd, env=env)


def at_a_terminal(argv: list, timeout: int, steps: tuple, *, cwd: str, env: dict) -> Ran:
    """A session at a terminal. Each step is a prompt, a command, or a function to call before the next one. Its `turns` are those of the prompts."""
    import fcntl, pty, termios  # not on Windows
    near, far = pty.openpty()
    fcntl.ioctl(far, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 160, 0, 0))

    def talk(live: Live):
        os.close(far)
        live.waits(lambda: "❯".encode() in live.said, IDLE)
        live.quiet(REST)
        for step in steps:
            if callable(step):
                step()
                continue
            first = len(seen)
            live.tells(step)
            live.quiet(0.7)
            live.tells("\r")
            if step.startswith("/"):
                live.quiet(REST)
                continue
            live.waits(lambda: any(row["who"] == "main" for row in seen[first:]), IDLE)
            live.quiet(REST)
            yield Ran(seen[first:])
    ran = _talked_to(argv, timeout, talk, os.fdopen(near, "r+b", buffering=0), stdin=far, stdout=far, stderr=far, cwd=cwd, env={**env, "TERM": "xterm-256color"})
    ran.out = re.sub(r"[^ -~]+", " ", ran.out)
    return ran


def verdict(label: str, ran: Ran, checks: dict, *facts: str) -> int:
    """Prints a line for each check, and `facts` with what the session printed where it failed; returns the exit code."""
    checks = {**checks, f"claude ended by itself, without an error (exit {'timed out' if ran.code is None else ran.code})": ran.code == 0}
    print(f"{label}:")
    for name, passed in checks.items():
        print("PASS" if passed else "FAIL", name)
    if all(checks.values()):
        return 0
    print(*facts, *([f"the session {ran.broken}"] if ran.broken else []), f"stderr: {ran.err[-2000:]}", f"stdout: {ran.out[-2000:]}", sep="\n")
    return 1
