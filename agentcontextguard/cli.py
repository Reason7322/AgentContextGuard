"""Polling policy and durable per-turn reservations."""

import argparse
from hashlib import sha256
from http.client import HTTPException
import json
import logging
import os
from pathlib import Path
import time

from websockets.exceptions import WebSocketException

from . import Agent, Config, Monitor, Refusal, require
from .adapters import Llama, connect


def directory(kind, fallback):
    root = Path(os.environ.get("XDG_" + kind + "_HOME") or Path.home() / fallback)
    require(root.is_absolute(), "invalid XDG directory")
    return root / "agentcontextguard"


def claim(marker):
    """Only one process can create this file. Even an empty file blocks retries."""
    parent = marker.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(parent.lstat().st_uid == os.getuid() and not parent.is_symlink()
            and parent.stat().st_mode & 0o077 == 0, "expected private state directory")
    try:
        stream = marker.open("xb")
    except FileExistsError:
        return False
    with stream:
        stream.write(b"reserved\n")
        stream.flush()
        os.fsync(stream.fileno())
    for path in (parent, parent.parent):
        fd = os.open(path, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return True


def check(config, monitor: Monitor, agent: Agent, state, mode):
    target = agent.active()
    sample = monitor.sample()
    if sample is None:
        return "idle slot"
    limit = config.limit(sample.capacity)
    usage = f"used={sample.used} capacity={sample.capacity} threshold={limit}"
    if target is None:
        return f"{usage} no active turn"
    key = sha256(json.dumps(target).encode()).hexdigest()
    marker = state / key
    usage += f" turn_key={key[:12]}"
    if sample.used < limit:
        return f"{usage} below threshold"
    try:
        marker.lstat()
    except FileNotFoundError:
        pass
    else:
        return f"{usage} already reserved"
    # Bracket the measurement with discovery and reject task switches.
    require(agent.active() == target, "active turn changed")
    latest = monitor.sample()
    require(latest and latest.task == sample.task and latest.capacity == sample.capacity
            and latest.used >= sample.used, "slot changed during validation")
    if mode in ("status", "dry-run"):
        return f"{usage} would steer"
    require(mode in ("once", "watch"), "invalid operation")
    if not claim(marker):
        return f"{usage} already reserved"
    try:
        agent.steer(target, config.message)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, Refusal) else type(exc).__name__
        raise Refusal(f"{usage} delivery unconfirmed ({reason}), "
                      "reservation retained, inspect turn") from exc
    return f"{usage} accepted"


def poll(config, mode):
    state = directory("STATE", ".local/state")
    with connect(config) as agent:
        return check(config, Llama(config), agent, state, mode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["setup", "status", "dry-run", "once", "watch", "install-service"],
                        help="setup creates a configuration, install-service writes an AppImage user unit")
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    logging.basicConfig(format="%(levelname)s %(message)s", level=logging.INFO)
    try:
        if args.mode == "install-service":
            from .service import install
            require(args.config is None, "install-service uses the default configuration only")
            return install(directory("CONFIG", ".config").parent)
        path = args.config or directory("CONFIG", ".config") / "config.toml"
        if args.mode == "setup":
            from .setup import setup
            return setup(path)
        config = Config.load(path)
    except (KeyboardInterrupt, EOFError):
        logging.error("%s cancelled", args.mode)
        return 2
    except Refusal as exc:
        logging.error("%s", exc)
        return 2
    except (OSError, ValueError, RuntimeError, HTTPException, WebSocketException) as exc:
        if args.mode in ("setup", "install-service"):
            logging.error("%s failed (%s), check paths and services", args.mode, type(exc).__name__)
        else:
            logging.error("cannot load configuration or workspace (%s), try setup",
                          type(exc).__name__)
        return 2
    previous = None
    while True:
        try:
            message = poll(config, args.mode)
            code = 0
        except Refusal as exc:
            message, code = str(exc), 1
        except (OSError, ValueError, RuntimeError, HTTPException, WebSocketException) as exc:
            message, code = f"check failed ({type(exc).__name__}), check services and state", 1
        if message != previous:
            logging.log(logging.ERROR if code else logging.INFO, "%s", message)
            previous = message
        if args.mode != "watch":
            return code
        try:
            time.sleep(config.interval)
        except KeyboardInterrupt:
            return 0
