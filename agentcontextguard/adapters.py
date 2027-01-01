"""One dedicated llama.cpp instance and a same-user Codex App Server."""

from contextlib import contextmanager
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import socket
import stat
import struct
import time
from urllib.parse import urlsplit

from websockets.sync.client import unix_connect

from . import Sample, Target, identifier, require


def decode(payload):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON field")
        return result

    return json.loads(payload, object_pairs_hook=unique)


def obj(value):
    require(isinstance(value, dict), "expected JSON object")
    return value


def single(values):
    require(isinstance(values, list) and len(values) == 1, "expected exactly one entry")
    return obj(values[0])


def counter(value):
    require(type(value) is int and value >= 0, "missing or invalid counter")
    return value


class Llama:
    def __init__(self, config):
        self.origin = urlsplit(config.endpoint)
        self.model = config.model

    def get(self, path):
        conn = HTTPConnection(self.origin.hostname, self.origin.port, timeout=3)
        try:
            conn.request("GET", path)
            response = conn.getresponse()
            require(response.status == 200, f"{path} returned HTTP {response.status}")
            body = response.read(1048577)
            require(len(body) <= 1048576, "oversized HTTP response")
            return decode(body)
        finally:
            conn.close()

    def sample(self):
        model = single(obj(self.get("/v1/models")).get("data"))
        require(model.get("id") == self.model, "model ID mismatch")
        slot = single(self.get("/slots"))
        capacity = counter(slot.get("n_ctx"))
        require(capacity and counter(obj(model.get("meta")).get("n_ctx")) == capacity,
                "model and slot capacities disagree")
        if slot.get("is_processing") is False:
            return None
        require(slot.get("is_processing") is True, "unknown slot activity")
        # llama.cpp reports the current token buffer including decoded tokens.
        used = counter(slot.get("n_prompt_tokens"))
        require(used <= capacity, "slot usage exceeds capacity")
        return Sample(counter(slot.get("id_task")), used, capacity)


@contextmanager
def connect(config):
    info = config.socket.lstat()
    require(stat.S_ISSOCK(info.st_mode) and info.st_uid == os.getuid(),
            "expected a Unix socket owned by this user")
    conn = unix_connect(path=str(config.socket), uri="ws://localhost/",
                        open_timeout=3, close_timeout=2, proxy=None)
    try:
        peer = conn.socket.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        require(struct.unpack("3i", peer)[1] == os.getuid(), "wrong socket peer")
        agent = Codex(conn, config)
        agent.call("initialize", {"clientInfo": {
            "name": "agentcontextguard", "version": "1.0.0rc1"}})
        conn.send(json.dumps({"method": "initialized"}))
        yield agent
    finally:
        conn.close()


class Codex:
    def __init__(self, conn, config):
        self.conn = conn
        self.config = config
        self.serial = 0

    def call(self, method, params):
        self.serial += 1
        self.conn.send(json.dumps(dict(id=self.serial, method=method, params=params)))
        deadline = time.monotonic() + 4
        for _ in range(128):
            remaining = deadline - time.monotonic()
            require(remaining > 0, f"{method} timed out")
            msg = obj(decode(self.conn.recv(timeout=remaining)))
            if "id" not in msg and isinstance(msg.get("method"), str):
                continue
            require(type(msg.get("id")) is int and msg["id"] == self.serial
                    and "method" not in msg, "unexpected RPC response")
            require("error" not in msg, f"{method} rejected")
            return obj(msg.get("result"))
        raise TimeoutError

    def active(self):
        page = self.call("thread/loaded/list", {"limit": 100})
        ids = page.get("data")
        require(page.get("nextCursor") is None and isinstance(ids, list)
                and len(ids) <= 100, "incomplete loaded thread list")
        selected = None
        for tid in ids:
            thread = obj(self.call("thread/read", {
                "threadId": identifier(tid), "includeTurns": False}).get("thread"))
            require(thread.get("id") == tid, "thread identity mismatch")
            status = obj(thread.get("status")).get("type")
            if status == "idle":
                continue
            require(status == "active", "unknown loaded thread state")
            require(selected is None, "multiple active threads")
            require(thread.get("source") in ("cli", "vscode", "appServer"),
                    "unsupported thread source")
            cwd = Path(identifier(thread.get("cwd")))
            require(cwd.is_absolute() and cwd.resolve(strict=True) == self.config.workspace,
                    "workspace mismatch")
            require(thread.get("modelProvider") == self.config.provider, "provider mismatch")
            row = single(self.call("thread/turns/list", {
                "threadId": tid, "limit": 1, "sortDirection": "desc",
                "itemsView": "notLoaded"}).get("data"))
            turn = obj(row.get("turn", row))
            for record in (thread, row, turn):
                require(record.get("model", self.config.model) == self.config.model
                        and record.get("modelProvider", self.config.provider)
                        == self.config.provider, "agent model mismatch")
            require(turn.get("status") == "inProgress", "no active turn")
            selected = Target(tid, identifier(turn.get("id")))
        return selected

    def steer(self, target, message):
        result = self.call("turn/steer", {
            "threadId": target.thread, "expectedTurnId": target.turn,
            "input": [{"type": "text", "text": message}]})
        require(result.get("turnId") == target.turn, "unconfirmed turn ID")
