"""Run either integration suite with SDK traffic restricted to one local peer."""

import base64
import collections
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from answers import answer

ROOT = Path(__file__).resolve().parents[1]
KEY = "synthetic-only"


def response(path, body):
    ident = uuid.uuid4().hex
    if path == "/v1/embeddings":
        inputs = body["input"]
        if isinstance(inputs, str) or isinstance(inputs[0], int):
            inputs = [inputs]
        data = []
        for i, item in enumerate(inputs):
            digest = hashlib.sha256(json.dumps(item).encode()).digest()
            vector = [n / 255 for n in digest]
            if body.get("encoding_format") == "base64":
                vector = base64.b64encode(struct.pack("<32f", *vector)).decode()
            data.append({"object": "embedding", "embedding": vector, "index": i})
        return {"object": "list", "model": body["model"], "data": data,
                "usage": {"prompt_tokens": 0, "total_tokens": 0}}
    content, tool = answer(body)
    if path == "/v1/responses":
        item = {"id": "msg_" + ident, "type": "message", "role": "assistant",
                "status": "completed", "content": [
                    {"type": "output_text", "text": content, "annotations": []}
                ]}
        if tool:
            item = {"id": "fc_" + ident, "call_id": "call_" + ident,
                    "type": "function_call", "name": tool[0],
                    "arguments": json.dumps(tool[1]), "status": "completed"}
        return {"id": "resp_" + ident, "object": "response", "created_at": 1,
                "model": body["model"], "status": "completed", "output": [item],
                "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
                          "input_tokens_details": {"cached_tokens": 0},
                          "output_tokens_details": {"reasoning_tokens": 0}}}
    if path != "/v1/chat/completions":
        raise ValueError("Unsupported fixture route")
    message = {"role": "assistant", "content": content}
    if tool:
        message["tool_calls"] = [{"id": "call_" + ident, "type": "function",
                                  "function": {"name": tool[0], "arguments": json.dumps(tool[1])}}]
    return {"id": "chatcmpl-" + ident, "object": "chat.completion", "created": 1,
            "model": body["model"], "choices": [{"index": 0, "message": message,
            "finish_reason": "tool_calls" if tool else "stop"}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}}


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        try:
            if self.headers.get("Authorization") != "Bearer " + KEY:
                raise ValueError("Only the synthetic credential is accepted")
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            result = response(self.path, body)
            encoded = json.dumps(result).encode()
            self.server.counts[self.path] += 1
            self.send_response(200)
        except Exception as error:
            self.server.failures += 1
            print(f"Unmatched fixture: {error}", flush=True)
            encoded = b'{"error":{"message":"No registered synthetic reply"}}'
            self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


def run(target):
    root = ROOT / target
    if any(p.name not in {".env.example", ".env.sample"} for p in root.glob(".env*")):
        raise SystemExit("Use a clean checkout without dotenv files")
    with tempfile.TemporaryDirectory() as home, ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server:
        server.counts = collections.Counter()
        server.failures = 0
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/v1"
        env = {"PATH": os.environ["PATH"], "HOME": home, "CI": "true",
               "OPENEVALS_FIXTURE": url, "OPENAI_BASE_URL": url, "OPENAI_API_BASE": url,
               "OPENAI_API_KEY": KEY, "LANGSMITH_TEST_TRACKING": "false",
               "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false",
               "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "NO_PROXY": "127.0.0.1"}
        if target == "python":
            env["PATH"] = str(root / ".venv/bin") + os.pathsep + env["PATH"]
            env["PYTHONPATH"] = str(ROOT / "ci")
            env["VIRTUAL_ENV"] = str(root / ".venv")
            cmd = [".venv/bin/python", "-m", "pytest", "-p", "pytest_asyncio.plugin",
                   "-p", "pytest_timeout", "-q", "-ra", "--tb=short", "tests"]
        else:
            env["NODE_OPTIONS"] = f"--require={ROOT / 'ci/guard.cjs'}"
            cmd = ["node", "node_modules/vitest/vitest.mjs", "run", "--maxWorkers=2"]
        result = subprocess.run(cmd, cwd=root, env=env)
        server.shutdown()
        print("Synthetic SDK requests", dict(server.counts))
        if result.returncode or server.failures:
            raise SystemExit(result.returncode or 1)
        if not all(server.counts[path] for path in ("/v1/embeddings", "/v1/chat/completions", "/v1/responses")):
            raise SystemExit("Missing synthetic SDK coverage")


if __name__ == "__main__":
    if sys.argv[1:] not in (["js"], ["python"]):
        raise SystemExit("Usage: python3 ci/replay.py js|python")
    run(sys.argv[1])
