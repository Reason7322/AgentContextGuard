"""Interactive, read-only service probes followed by an atomic TOML save."""

import json
import os
from pathlib import Path
import shlex
import tempfile
import tomllib

from . import Config, Refusal, absolute, identifier, require, validate_endpoint
from .adapters import Llama, counter, obj, open_socket, single


def ask(label, default=None):
    suffix = f" [{default}]" if default is not None else ""
    answer = input(f"{label}{suffix}: ").strip()
    if not answer and default is not None:
        return str(default)
    require(answer, f"{label} is required")
    return answer


def choose(label, options, default=None):
    for index, value in enumerate(options, 1):
        print(f"  {index}. {value}")
    if options:
        label += " (number or explicit value)"
        default = 1 if len(options) == 1 else None
    answer = ask(label, default)
    if answer.isdecimal():
        require(1 <= int(answer) <= len(options), "invalid selection")
        return options[int(answer) - 1]
    return answer


def sockets(home):
    paths = []
    for path in (home / "app-server.sock",
                 home / "app-server-control" / "app-server-control.sock"):
        if path.is_socket() and path.stat().st_uid == os.getuid():
            resolved = identifier(str(path.resolve(strict=True)))
            if resolved not in paths:
                paths.append(resolved)
    return paths


def profile(home, provider):
    try:
        with (home / "config.toml").open("rb") as stream:
            settings = tomllib.load(stream)
    except FileNotFoundError:
        return [], None
    providers = obj(settings.get("model_providers", {}))
    url = obj(providers.get(provider, {})).get("base_url")
    hints = []
    if url is not None:
        origin = identifier(url).rstrip("/").removesuffix("/v1")
        hints.append(validate_endpoint(origin))
    model = settings.get("model") if settings.get("model_provider") == provider else None
    return hints, model


def save(path, text):
    # Link a completed private file without replacing even a racing writer.
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(text.encode())
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name, path)


def setup(path):
    print(f"Create {path}")
    require(not os.path.lexists(path),
            "configuration already exists, use --config with a new filename")
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    print("Use a trusted Codex server with one loaded thread. No instructions will be sent.")
    candidates = sockets(home)
    socket = absolute(choose("Codex Unix socket", candidates)).resolve(strict=True)
    with open_socket(socket) as agent:
        threads = list(agent.loaded())
    require(len(threads) == 1, "setup requires exactly one loaded Codex thread")
    thread = threads[0]
    require(thread.get("source") in ("cli", "vscode", "appServer"),
            "unsupported thread source")
    provider = identifier(thread.get("modelProvider"))
    cwd = identifier(thread.get("cwd"))
    require(Path(cwd).is_absolute(), "invalid thread workspace")
    print(f"Provider: {provider}\nWorkspace: {cwd}")
    hints, expected = profile(home, provider) if str(socket) in candidates else ([], None)
    endpoint = validate_endpoint(choose("llama.cpp HTTP origin", hints, Config.endpoint))
    require(not hints or endpoint in hints,
            "endpoint differs from provider configuration, check CODEX_HOME")
    model = Llama.discover(endpoint)
    name = identifier(model.get("id"))
    require(expected is None or expected == name, "profile model mismatch")
    require(thread.get("model", name) == name, "thread model mismatch")
    capacity = counter(obj(model.get("meta")).get("n_ctx"))
    require(capacity > 0, "missing context capacity")
    print(f"Model: {name}\nContext: {capacity} tokens")
    threshold = ask("Threshold (percentage or token count)", Config.threshold)
    interval = ask("Polling interval in seconds", Config.interval)
    require(interval.isdecimal(), "enter whole seconds")
    values = dict(socket=str(socket), endpoint=endpoint, workspace=cwd, provider=provider,
                  model=name, threshold=int(threshold) if threshold.isdecimal() else threshold,
                  interval=int(interval), message=ask("Checkpoint message", Config.message))
    text = "dedicated = true\n" + "".join(
        f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in values.items())
    config = Config.parse(tomllib.loads(text))
    limit = config.limit(capacity)
    print(f"\n{text}Trigger at {limit} of {capacity} tokens.")
    answer = ask("Is this model and endpoint exclusive to this Codex provider and session,"
                 " with no other clients or background requests?", "no")
    require(answer.lower() in ("yes", "y"), "exclusive pairing required, nothing saved")
    # Repeat discovery after user input, including idle capacity validation.
    Llama(config).sample(expected_capacity=capacity)
    with open_socket(socket, config) as agent:
        latest = single(list(agent.loaded()))
        for key in ("id", "cwd", "source", "modelProvider", "model"):
            require(latest.get(key) == thread.get(key), "thread changed during setup")
        agent.select([latest])
    if ask("Save this configuration?", "no").lower() not in ("yes", "y"):
        print("Cancelled. Nothing saved.")
        return 0
    save(path, text)
    print(f"Saved {path}\nNext: agent-context-guard dry-run --config {shlex.quote(str(path))}")
    return 0
