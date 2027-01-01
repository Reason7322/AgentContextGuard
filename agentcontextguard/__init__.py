"""Shared configuration and adapter contracts."""

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib
from typing import NamedTuple, Protocol


class Refusal(Exception):
    """Safe, user-facing reason for skipping a check."""


def require(condition, reason):
    if not condition:
        raise Refusal(reason)


def identifier(value):
    require(isinstance(value, str) and value.strip() and value == value.strip()
            and value.isprintable(), "invalid or missing identifier")
    return value


def absolute(value):
    path = Path(identifier(value)).expanduser()
    require(path.is_absolute(), "use absolute or home-relative paths")
    return path


def validate_endpoint(endpoint):
    match = isinstance(endpoint, str) and re.fullmatch(
        r"http://(?:127\.0\.0\.1|localhost|\[::1\]):([1-9][0-9]{0,4})", endpoint)
    require(match and int(match[1]) <= 65535, "expected HTTP loopback origin with port")
    return endpoint


@dataclass(frozen=True)
class Config:
    model: str
    provider: str
    workspace: Path
    socket: Path
    dedicated: bool
    endpoint: str = "http://127.0.0.1:8080"
    interval: int = 5
    threshold: str | int = "85%"
    message: str = "Pause new work. Save progress and write a handoff, then stop."

    @classmethod
    def load(cls, path):
        with path.open("rb") as stream:
            data = tomllib.load(stream)
        return cls.parse(data)

    @classmethod
    def parse(cls, values):
        data = dict(values)
        for key in ("model", "provider", "workspace", "socket", "dedicated"):
            require(key in data, f"missing setting {key}")
        require(data.keys() <= cls.__annotations__.keys(), "unknown configuration key")
        data["socket"] = absolute(data["socket"])
        workspace = absolute(data["workspace"]).resolve(strict=True)
        require(workspace.is_dir() and workspace.parent != workspace, "invalid workspace")
        data["workspace"] = workspace
        config = cls(**data)
        identifier(config.model)
        identifier(config.provider)
        require(config.dedicated is True, "dedicated server and provider required")
        require(isinstance(config.message, str) and config.message.strip()
                and len(config.message) <= 16384, "invalid checkpoint message")
        require(type(config.interval) is int and 1 <= config.interval <= 3600,
                "interval must be 1..3600 seconds")
        validate_endpoint(config.endpoint)
        t = config.threshold
        require((type(t) is int and t > 0) or
                (isinstance(t, str) and re.fullmatch(r"(?:[1-9][0-9]?|100)%", t)),
                "threshold must be positive tokens or 1%..100%")
        return config

    def limit(self, capacity):
        if isinstance(self.threshold, int):
            require(self.threshold <= capacity, "threshold exceeds context")
            return self.threshold
        return (capacity * int(self.threshold[:-1]) + 99) // 100


class Sample(NamedTuple):
    task: int
    used: int
    capacity: int


class Target(NamedTuple):
    thread: str
    turn: str


class Monitor(Protocol):
    def sample(self) -> Sample | None: ...


class Agent(Protocol):
    def active(self) -> Target | None: ...
    def steer(self, target: Target, message: str) -> None: ...
