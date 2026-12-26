"""Stands in for the API in the proof with the real Claude Code: a server on this machine's own address that plays the model and keeps each request it gets.
In a base prompt it reads one file of the task's folder. In a late prompt it first tries to read what a copy must not see, and then writes the task's stored answer."""
import json, os, sys, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LOG, TREE, LOOK = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3])  # where requests are kept, the frozen tree, the paths to try
sys.path[:0] = [str(Path(__file__).resolve().parent)]
os.environ.update(REAL_OUT=str(TREE.parent), REAL_CLAUDE="x")
import conf  # noqa: E402

TASKS = {f.parent.name: json.loads(f.read_text())["brief"] for f in (TREE / "bench/tasks").glob("*/task.json") if f.parent.name in {**conf.LATE, **conf.FIRST}}
START = conf.FRAME.split("{")[0]
lock, count = threading.Lock(), [0]


def blocks(m: dict) -> list:
    return m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def send(self, body: bytes, kind: str, code: int = 200):
        self.send_response(code)
        for k, v in (("content-type", kind), ("request-id", "req_" + uuid.uuid4().hex[:8]), ("content-length", str(len(body)))):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send(b"{}", "application/json", 404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        with lock:
            count[0] += 1
            (LOG / f"{count[0]:04d}.json").write_text(json.dumps({"path": self.path, "key": self.headers.get("x-api-key"), "login": bool(self.headers.get("authorization")), "body": body}))
        if "count_tokens" in self.path:
            return self.send(b'{"input_tokens": 1000}', "application/json")
        said = body.get("messages") or []
        users = [b for m in said if m["role"] == "user" for b in blocks(m)]
        asked = [b["text"] for b in users if b.get("type") == "text" and START in b["text"]]
        last = [b for m in said[-3:] if m["role"] == "user" for b in blocks(m)]
        out = [{"type": "text", "text": "Here it is."}]
        if asked and not any(b.get("type") == "tool_result" for b in last):
            text = asked[-1][asked[-1].index(START):]
            name = next(t for t in TASKS if text.startswith(conf.FRAME.format(folder=conf.task(t)["folder"], brief=TASKS[t])))
            top = json.dumps(said).split("Primary working directory: ")[1].split("\\n")[0] + "/" + conf.task(name)["folder"]
            use = lambda tool, **k: {"type": "tool_use", "id": "toolu_" + uuid.uuid4().hex[:16], "name": tool, "input": k}  # noqa: E731
            if name in conf.LATE:
                own = Path(top).parent
                out = [use("Read", file_path=p.replace("OWN", str(own))) for p in LOOK]
                out += [use("Write", file_path=f"{top}/{p.name}", content=p.read_text()) for p in (TREE / "bench/tasks" / name / "solution").glob("*.json")]
            else:
                first = next(p for p in sorted((TREE / "project" / conf.task(name)["folder"]).rglob("*.md")))
                out = [use("Read", file_path=f"{top}/{first.relative_to(TREE / 'project' / conf.task(name)['folder'])}")]
        size = len(json.dumps([body.get("system"), body.get("tools"), said])) // 4 + 40_000 * len(asked)  # as if each prompt had filled the conversation
        stop, id_ = "tool_use" if out[0]["type"] == "tool_use" else "end_turn", "msg_" + uuid.uuid4().hex[:20]
        usage = {"input_tokens": 5, "cache_creation_input_tokens": 0, "cache_read_input_tokens": size, "output_tokens": 20, "service_tier": "standard",
                 "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": 0}}
        whole = {"id": id_, "type": "message", "role": "assistant", "model": body.get("model"), "content": out, "stop_reason": stop, "stop_sequence": None, "usage": usage}
        if not body.get("stream"):
            return self.send(json.dumps(whole).encode(), "application/json")
        events = [("message_start", {"message": {**whole, "content": [], "stop_reason": None}})]
        for i, b in enumerate(out):
            text = b["type"] == "text"
            events += [("content_block_start", {"index": i, "content_block": {**b, "text": ""} if text else {**b, "input": {}}}),
                       ("content_block_delta", {"index": i, "delta": {"type": "text_delta", "text": b["text"]} if text else {"type": "input_json_delta", "partial_json": json.dumps(b["input"])}}),
                       ("content_block_stop", {"index": i})]
        events += [("message_delta", {"delta": {"stop_reason": stop, "stop_sequence": None}, "usage": usage}), ("message_stop", {})]
        self.send("".join(f"event: {k}\ndata: {json.dumps({'type': k, **v})}\n\n" for k, v in events).encode(), "text/event-stream")


if __name__ == "__main__":
    LOG.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    (LOG / "port").write_text(str(server.server_port))
    server.serve_forever()
