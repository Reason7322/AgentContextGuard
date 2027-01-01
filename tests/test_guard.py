import json
import os
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import Mock, patch

from websockets.sync.server import unix_serve

from agentcontextguard import Config, Refusal, Sample, Target
from agentcontextguard.adapters import Codex, Llama
from agentcontextguard.cli import check


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "config.toml"
        self.sock = self.root / "app.sock"
        self.state = self.root / "state"
        self.settings = dict(model="local-code", provider="local", dedicated=True,
                             socket=str(self.sock), workspace=str(self.root),
                             message="Write handoff")
        self.config = self.load()
        self.slot = dict(n_ctx=100, n_prompt_tokens=85, is_processing=True,
                         id_task=7, next_token=[dict(n_decoded=20)])
        self.model = dict(id="local-code", meta=dict(n_ctx=100))
        self.thread = dict(id="t", cwd=str(self.root), source="cli",
                           modelProvider="local", status=dict(type="active"))
        self.turn = dict(id="x", status="inProgress")
        self.page = dict(data=["t"])
        self.responses = {"initialize": {}, "thread/loaded/list": self.page,
                          "thread/read": dict(thread=self.thread),
                          "thread/turns/list": dict(data=[self.turn]),
                          "turn/steer": dict(turnId="x")}

    def load(self, **kw):
        self.file.write_text("".join(f"{k} = {json.dumps(v)}\n"
                                     for k, v in (self.settings | kw).items()))
        return Config.load(self.file)


class Policy(Fixture):
    def test_limit(self):
        self.assertEqual(self.config.limit(101), 86)
        self.assertEqual(self.load(threshold="100%").limit(101), 101)
        self.assertEqual(self.load(threshold=30).limit(100), 30)
        with self.assertRaises(Refusal):
            self.load(threshold=101).limit(100)

    def test_bad_config(self):
        for endpoint in ["https://example.org", "http://localhost@127.0.0.1:8080",
                         "http://127.0.0.1:8000/path", "http://localhost:65536"]:
            with self.assertRaises(Refusal):
                self.load(endpoint=endpoint)
        for arg in [dict(threshold=v) for v in [True, 0, -1, "0%", "101%", 1.1]] + [
                dict(interval=False), dict(socket="relative"), dict(dedicated=False),
                dict(message="  "), dict(model=""), dict(typo=True)]:
            with self.subTest(arg=arg), self.assertRaises(Refusal):
                self.load(**arg)

    def sample(self, slots):
        backend = Llama(self.config)
        backend.get = Mock(side_effect=[dict(data=[self.model]), slots])
        return backend.sample()

    def test_counters(self):
        for value in (0, 84, 85, 100):
            self.assertEqual(self.sample([dict(self.slot, n_prompt_tokens=value)]).used, value)
        self.assertIsNone(self.sample([dict(self.slot, is_processing=False)]))
        for slots in [[], [self.slot, self.slot], [{}], [dict(self.slot, n_ctx=99)],
                      [dict(self.slot, is_processing=1)], [dict(self.slot, id_task=None)]] + [
                [dict(self.slot, n_prompt_tokens=n)] for n in [None, -1, 101, True, 1.5]]:
            with self.assertRaises(Refusal):
                self.sample(slots)
        self.model["id"] += "-other"
        with self.assertRaises(Refusal):
            self.sample([self.slot])

    def active(self):
        agent = Codex(None, self.config)
        agent.call = lambda method, params: self.responses[method]
        return agent.active()

    def test_selection(self):
        self.assertEqual(self.active(), Target("t", "x"))
        self.thread["status"]["type"] = "idle"
        self.assertIsNone(self.active())
        self.thread["status"]["type"] = "active"
        for record, changes in [(self.thread, dict(cwd=str(self.root.parent))),
                                (self.thread, dict(modelProvider="cloud")),
                                (self.thread, dict(id="wrong")),
                                (self.thread, dict(source="subAgent")),
                                (self.page, dict(nextCursor="more")),
                                (self.turn, dict(model="wrong")),
                                (self.turn, dict(status="completed"))]:
            with patch.dict(record, changes), self.assertRaises(Refusal):
                self.active()

    def test_ambiguity(self):
        agent = Codex(None, self.config)
        agent.call = Mock(side_effect=[dict(data=["t", "u"]), dict(thread=self.thread),
                                      dict(data=[self.turn]), dict(thread=dict(self.thread, id="u"))])
        with self.assertRaisesRegex(Refusal, "multiple"):
            agent.active()

    def test_races(self):
        for new_turn, new_task in [("y", 7), ("x", 8)]:
            agent, monitor = Mock(), Mock()
            agent.active.side_effect = [Target("t", "x"), Target("t", new_turn)]
            monitor.sample.side_effect = [Sample(7, 85, 100), Sample(new_task, 86, 100)]
            with self.assertRaises(Refusal):
                check(self.config, monitor, agent, self.state, "once")
            agent.steer.assert_not_called()
            self.assertFalse(self.state.exists())

    def test_rpc_failure(self):
        for error in [TimeoutError(), '{"id":0,"id":1,"result":{}}', '{"id":2,"result":{}}', '[]', '{"id":true}']:
            conn = Mock()
            conn.recv.side_effect = [error]
            with self.assertRaises((TimeoutError, Refusal)):
                Codex(conn, self.config).active()


class Integration(Fixture):
    def setUp(self):
        super().setUp()
        self.calls = []
        self.failure = None
        self.http_code = 200
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                data = {"/slots": [fixture.slot], "/v1/models": dict(data=[fixture.model])}
                self.send_response(fixture.http_code)
                self.end_headers()
                self.wfile.write(b"{" if fixture.failure == "json"
                                 else json.dumps(data[self.path]).encode())

        http = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(http.server_close)
        self.http = http
        self.start(http, poll_interval=0.02)
        self.load(endpoint=f"http://127.0.0.1:{http.server_port}")
        ws = unix_serve(self.handler, path=str(self.sock))
        self.start(ws)

    def start(self, server, **kw):
        runner = Thread(target=server.serve_forever, kwargs=kw, daemon=True)
        runner.start()
        self.addCleanup(runner.join, 2)
        self.addCleanup(server.shutdown)

    def handler(self, ws):
        for raw in ws:
            req = json.loads(raw)
            method = req["method"]
            if method == "initialized":
                continue
            if method == "turn/steer":
                self.calls.append(req["params"])
                if self.failure == "disconnect":
                    return
            response = dict(result=self.responses[method])
            if method == "turn/steer" and self.failure == "reject":
                response = dict(error={"code": -1, "message": "stale"})
            ws.send('{"method":"notice"}')
            ws.send(json.dumps(dict(id=req["id"], **response)))

    def invoke(self, mode="once", code=0, answers=""):
        exe = os.environ.get("GUARD_CLI")
        command = [exe] if exe else [sys.executable, "-c",
                                    "from agentcontextguard.cli import main; exit(main())"]
        result = subprocess.run([*command, mode, "--config", str(self.file)],
                                env=dict(os.environ, XDG_STATE_HOME=str(self.state),
                                         CODEX_HOME=str(self.root)), input=answers,
                                capture_output=True, text=True, timeout=12)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout + result.stderr

    def wizard(self, answers, code=0, discover=True):
        self.file = self.root / "guard" / "config.toml"
        if discover:
            (self.root / "app-server.sock").symlink_to(self.sock)
            (self.root / "config.toml").write_text(
                f'[model_providers.local]\nbase_url = "http://127.0.0.1:{self.http.server_port}/v1"\n')
        output = self.invoke("setup", code, answers)
        self.assertFalse(self.calls)
        self.assertFalse(self.state.exists())
        if code:
            self.assertFalse(self.file.exists())
        return output

    def test_setup_detect_and_roundtrip(self):
        message = 'Save "notes" and C:\\work ✓'
        output = self.wizard(f"\n\n80\n9\n{message}\nyes\nyes\n")
        self.assertIn("Trigger at 80 of 100", output)
        config = Config.load(self.file)
        self.assertEqual(config.message, message)
        self.assertEqual(config.socket, self.sock)
        self.assertEqual(config.interval, 9)
        self.assertEqual(config.threshold, 80)
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)
        self.assertIn("would steer", self.invoke("dry-run"))
        original = self.file.read_bytes()
        self.assertIn("already exists", self.invoke("setup", 2))
        self.assertEqual(original, self.file.read_bytes())
        self.assertFalse(self.calls)

    def test_setup_ambiguous_socket(self):
        control = self.root / "app-server-control"
        control.mkdir()
        other = unix_serve(self.handler, path=str(control / "app-server-control.sock"))
        self.start(other)
        self.assertIn("is required", self.wizard("\n", 2))

    def test_setup_profile_mismatch(self):
        self.wizard("", 2)
        (self.root / "config.toml").write_text(
            'model_provider = "local"\nmodel = "other"\n')
        answers = f"\nhttp://127.0.0.1:{self.http.server_port}\n"
        self.assertIn("profile model mismatch", self.invoke("setup", 2, answers))
        self.assertFalse(self.file.exists())

    def test_setup_explicit_idle(self):
        self.slot["is_processing"] = False
        self.thread["status"]["type"] = "idle"
        self.wizard(f"{self.sock}\nhttp://127.0.0.1:{self.http.server_port}\n"
                    "\n\n\ny\ny\n", discover=False)
        self.assertEqual(Config.load(self.file).threshold, "85%")
        self.assertIn("idle slot", self.invoke("dry-run"))

    def test_setup_cancel(self):
        self.wizard("\n\n\n\n\ny\nn\n")
        self.assertFalse(self.file.exists())
        self.assertIn("exclusive pairing", self.invoke("setup", 2, "\n\n\n\n\nn\n"))
        self.assertIn("cancelled", self.invoke("setup", 2))
        self.assertFalse(self.file.exists())

    def test_setup_reject(self):
        self.assertIn("exceeds context", self.wizard("\n\n101\n\n\n", 2))
        self.assertIn("loopback", self.invoke("setup", 2, "\nhttps://example.org\n"))
        self.slot["n_ctx"] = 200
        self.assertIn("disagree", self.invoke("setup", 2, "\n\n\n\n\ny\n"))
        self.thread["model"] = "wrong"
        self.assertIn("model mismatch", self.invoke("setup", 2, "\n\n"))
        self.page["data"] = ["t", "t"]
        self.assertIn("exactly one", self.invoke("setup", 2, "\n"))
        self.assertFalse(self.file.exists())
        self.assertFalse(self.calls)

    def test_read_only(self):
        for mode in ("status", "dry-run"):
            self.assertIn("would steer", self.invoke(mode))
        self.slot["n_prompt_tokens"] = 84
        self.assertIn("below threshold", self.invoke())
        self.assertFalse(self.calls)
        self.assertFalse(self.state.exists())

    def test_restart_and_race(self):
        with ThreadPoolExecutor(2) as pool:
            outputs = list(pool.map(self.invoke, ["once", "once"]))
        self.assertEqual(sum("accepted" in out for out in outputs), 1)
        self.assertIn("already reserved", self.invoke())
        self.assertEqual(self.calls, [dict(threadId="t", expectedTurnId="x",
                                           input=[dict(type="text", text="Write handoff")])])
        self.turn["id"] = self.responses["turn/steer"]["turnId"] = "y"
        self.assertIn("accepted", self.invoke())
        self.assertEqual(len(self.calls), 2)

    def test_unconfirmed(self):
        for failure in ("reject", "disconnect", "wrong-id"):
            self.failure = self.turn["id"] = failure
            self.assertIn("unconfirmed", self.invoke(code=1))
            self.assertIn("already reserved", self.invoke())
        self.assertEqual(len(self.calls), 3)

    def test_state_failure(self):
        self.state.write_text("unavailable")
        self.invoke(code=1)
        self.assertFalse(self.calls)

    def test_missing_http(self):
        self.http.shutdown()
        self.http.server_close()
        self.invoke(code=1)
        self.assertFalse(self.calls)

    def test_services(self):
        self.failure = "json"
        self.invoke(code=1)
        self.http_code = 302
        self.invoke(code=1)
        self.sock.unlink()
        self.invoke(code=1)
        self.file.write_text("bad = ")
        self.invoke(code=2)
        self.assertFalse(self.calls)
        self.assertFalse(self.state.exists())
