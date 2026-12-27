"""Stands in for the API in the proof with the real Claude Code: a server on this machine's own address that plays the model and keeps each request it gets.
A conversation gets the stored solution of the task's prompt, written with the Write tool, and then a last word, or the solution's answer.txt. A single task starts an agent before that. A request without tools is the plugin's own, or Claude Code's:
it gets one word. api.py LOG TASKS WORDS: where requests are kept, the folder of tasks, and {a text in the request: the word}, the first that fits, else "no idea". A word such as !404 is a failure with that status."""
import json, sys, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LOG, TASKS, WORDS = Path(sys.argv[1]), Path(sys.argv[2]), json.loads(sys.argv[3])
AGENT = "Read what is here, for the made-up model."
PROMPTS = []  # (text, folder of the solution)
for f in sorted(TASKS.glob("*/task.json")):
    t = json.loads(f.read_text())
    PROMPTS += [(p["brief"], f.parent / f"solution-{i}") for i, p in enumerate(t["prompts"], 1)] if t.get("prompts") else [(t["brief"], f.parent / "solution")]
lock, count = threading.Lock(), [0]


def blocks(m: dict) -> list:
    return m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]


def reply(body: dict) -> list:
    said = body.get("messages") or []
    if not body.get("tools"):
        text = json.dumps(said)
        return [{"type": "text", "text": next((word for key, word in WORDS.items() if key in text), "no idea")}]
    texts = [(i, b.get("text") or "") for i, m in enumerate(said) if m["role"] == "user" for b in blocks(m) if b.get("type") == "text"]
    asked = [(i, where) for i, text in texts for brief, where in PROMPTS if brief in text]
    files = [p for p in sorted(asked[-1][1].rglob("*")) if p.is_file() and "__pycache__" not in p.parts and p.name not in ("answer.txt", "remove.txt")] if asked else []
    since = [b for m in said[asked[-1][0]:] for b in blocks(m) if b.get("type") == "tool_use"] if asked else []
    if files and not since and asked[-1][1].name == "solution" and any(t["name"] == "Agent" for t in body["tools"]):  # a single task starts an agent first
        return [{"type": "tool_use", "id": "toolu_" + uuid.uuid4().hex[:16], "name": "Agent", "input": {"description": "Read the files", "prompt": AGENT, "subagent_type": "general-purpose", "run_in_background": False}}]
    if files and not any(b["name"] == "Write" for b in since):
        where = asked[-1][1]
        top = json.dumps(said).split("Primary working directory: ")[1].split("\\n")[0] if "Primary working directory: " in json.dumps(said) else json.dumps(body.get("system")).split("Primary working directory: ")[1].split("\\n")[0]
        return [{"type": "tool_use", "id": "toolu_" + uuid.uuid4().hex[:16], "name": "Write", "input": {"file_path": f"{top}/{p.relative_to(where)}", "content": p.read_text()}}
                for p in files]
    words = asked[-1][1] / "answer.txt" if asked else None
    return [{"type": "text", "text": words.read_text() if words and words.is_file() else "Here it is.\n\nDONE"}]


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
        id_ = "msg_" + uuid.uuid4().hex[:20]
        with lock:
            count[0] += 1
            (LOG / f"{count[0]:04d}.json").write_text(json.dumps({"path": self.path, "key": self.headers.get("x-api-key"), "login": bool(self.headers.get("authorization")), "id": id_, "body": body}))
        if "count_tokens" in self.path:
            return self.send(b'{"input_tokens": 1000}', "application/json")
        if not body.get("messages"):
            return self.send(b"{}", "application/json", 404)
        out = reply(body)
        if (out[0].get("text") or "").startswith("!"):  # a word such as !404 is an answer with that status
            return self.send(b'{"type": "error", "error": {"type": "api_error", "message": "made up"}}', "application/json", int(out[0]["text"][1:]))
        stop = "tool_use" if out and out[0]["type"] == "tool_use" else "end_turn"
        usage = {"input_tokens": 5, "cache_creation_input_tokens": 0, "cache_read_input_tokens": len(json.dumps(body)) // 4, "output_tokens": 20, "service_tier": "standard",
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
